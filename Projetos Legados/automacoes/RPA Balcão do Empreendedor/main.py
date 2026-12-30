from Playwright_Manager.chrome_ import Chrome_Manager

from time import monotonic
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError, Error as PlaywrightError

import config
from Execution_Logger import ExecutionLogger
from Microsoft.microsoft_apps import Outlook
from windows_storage import read_credentials
import requests

import pandas as pd

from pathlib import Path
from datetime import datetime



# ============================================================
# CONFIGURAÇÕES
# ============================================================

downloads = config.downloads_path
chrome_args = config.arguments
enterprising_url = config.entreprising_url



# ============================================================
# XPATHS
# ============================================================

XPATH_ANALISES = (
    '//*[@id="ctl00_ContentPlaceHolder1_trvAnalises"]/table[1]'
)

JS_LISTAR_SOLICITACOES_ANALISES = r"""
() => {
const tabela = document.getElementById(
    'ctl00_ContentPlaceHolder1_tabOpcoes_TabPanel1_grvSolicitacoesTab2'
);

if (!tabela) {
    return [];
}

const botoes = tabela.querySelectorAll(
    'input[id$="_imgAnalises"]'
);

return Array.from(botoes).filter(botao => {
    const estilo = getComputedStyle(botao);
    return botao.getClientRects().length > 0 &&
        estilo.visibility === 'visible' && !botao.disabled;
}).map(botao => {

    const linha = botao.closest('tr');

    const solicitacao = linha?.querySelector(
        'span[id$="_lblSol"]'
    )?.innerText.trim() || 'Não identificada';

    const assunto = linha?.querySelector(
        'span[id$="_lblAssunto"]'
    )?.innerText.trim() || 'Não identificado';

    return {
        id: botao.id,
        solicitacao: solicitacao,
        assunto: assunto
    };
});
}
"""


# ============================================================
# JAVASCRIPT
# ============================================================

JS_ANALISAR_INFORMATIVOS = r"""
() => {

const raiz = document.getElementById(
    'ctl00_ContentPlaceHolder1_trvAnalises'
);

if (!raiz) {
    return [];
}

const tabelas = Array.from(raiz.querySelectorAll('table.tabelaAnalises')).filter(t => t.getClientRects().length);
const resultados = [];

for (const tabela of tabelas) {

    const linhas = Array.from(tabela.rows);

    // SITUAÇÃO
    const linhaSituacao = linhas.find(linha => {

        const primeiraCelula = linha.cells[0];

        if (!primeiraCelula) {
            return false;
        }

        const titulo = primeiraCelula.innerText
            .replace(/\s+/g, ' ')
            .trim();

        return titulo === 'Situação:';
    });

    const situacao = linhaSituacao && linhaSituacao.cells[1]
        ? linhaSituacao.cells[1].innerText
            .replace(/\s+/g, ' ')
            .trim()
        : 'Situação não identificada';

    // NÚMERO DA ANÁLISE
    const linhaAnalise = linhas.find(linha => {

        const primeiraCelula = linha.cells[0];

        return primeiraCelula &&
            primeiraCelula.innerText
                .replace(/\s+/g, ' ')
                .trim() === 'Análise:';
    });

    const numeroAnalise = linhaAnalise && linhaAnalise.cells[1]
        ? linhaAnalise.cells[1].innerText.trim()
        : 'Não identificado';

    // DESPACHO
    const linhaDespacho = linhas.find(linha => {

        const primeiraCelula = linha.cells[0];

        return primeiraCelula &&
            primeiraCelula.innerText
                .replace(/\s+/g, ' ')
                .trim() === 'Despacho:';
    });

    const despacho = linhaDespacho && linhaDespacho.cells[1]
        ? linhaDespacho.cells[1].innerText.trim()
        : '';

    // INFORMATIVOS
    const linhaInformativos = linhas.find(linha => {

        const primeiraCelula = linha.cells[0];

        return primeiraCelula &&
            primeiraCelula.innerText
                .replace(/\s+/g, ' ')
                .trim() === 'Informativos:';
    });

    const informativos = linhaInformativos && linhaInformativos.cells[1]
        ? linhaInformativos.cells[1].innerText.trim()
        : '';

    // ADICIONA TODAS AS ANÁLISES
    resultados.push({
        analise: numeroAnalise,
        situacao: situacao,
        informativos: informativos,
        despacho: despacho
    });
}

return resultados;
}
"""


# ============================================================
# PROCESSAMENTO
# ============================================================

def enviar_relatorio_outlook(caminho_relatorio):
    credenciais = read_credentials()
    chaves = ('CLIENT_ID', 'TENANT_ID', 'CLIENT_SECRET')
    faltantes = [chave for chave in chaves if not (credenciais.get(chave) or '').strip()]
    if faltantes:
        raise RuntimeError('Credenciais Microsoft ausentes: ' + ', '.join(faltantes))
    try:
        outlook = Outlook(
            client_id=credenciais['CLIENT_ID'].strip(),
            tenant_id=credenciais['TENANT_ID'].strip(),
            client_secret=credenciais['CLIENT_SECRET'],
            sender='suporte.ti3@grupoefe.com.br'
        )
        outlook.send_mail(
            remittee='legalizacao@efecontabilidade.com.br',
            subject='Relatório de Análises - Balcão do Empreendedor',
            body='Relatório de análises localizadas dos clientes no Balcão do Empreendedor:',
            attachments=[str(caminho_relatorio)]
        )
    except requests.RequestException:
        raise RuntimeError('Falha de comunicação com Microsoft Graph; confirme os itens enviados antes de repetir.') from None


def run_process(planilha, on_status=None, on_log=None, settings=None):
    from rpa_workflow import load_clients, load_settings, finish, read_requests, read_details, read_notice, read_profile
    settings = settings or load_settings()

    fluxo_completo = False
    caminho_exportado = None
    diagnostics = ExecutionLogger(config.logs_path)
    diagnostics.event('INFO', 'Execution started')
    diagnostics.event('INFO', 'Previous log cleared')

    def log(*partes):

        mensagem = ' '.join(map(str, partes))

        diagnostics.event('INFO', 'Workflow message')

    def status(texto):

        diagnostics.event('INFO', texto)
        if on_status:
            on_status(texto)
        if on_log:
            on_log(texto)

    # --------------------------------------------------------
    # LEITURA DA PLANILHA
    # --------------------------------------------------------

    try:
        df = load_clients(planilha)
    except Exception as erro:
        diagnostics.capture(erro)
        raise

    # Dados que serão exportados para o relatório
    relatorio = []

    colunas_relatorio = [
        'Razão Social',
        'CNPJ/CPF',
        'Solicitação',
        'Assunto',
        'Análise',
        'Situação',
        'Informativos',
        'Despacho'
    ]

    log('=' * 55)
    log('INICIANDO RPA BALCÃO DO EMPREENDEDOR')
    log(f'Planilha: {planilha}')
    log(f'Clientes encontrados: {len(df)}')
    log('=' * 55)

    log(f'Diagnóstico local: {diagnostics.path}' if diagnostics.enabled else 'Aviso: não foi possível criar o arquivo de diagnóstico.')
    CHROME = None

    try:

        # ----------------------------------------------------
        # INICIALIZAÇÃO DO NAVEGADOR
        # ----------------------------------------------------

        log('Inicializando navegador...')

        CHROME = Chrome_Manager(
            arg_options=chrome_args,
            url=enterprising_url,
            destination=downloads,
            waiting=45,
            headless=False,
            channel=config.browser_channel,
            diagnostics=diagnostics
        )


        # Fecha automaticamente avisos fiscais que bloqueiam interações.
        # Only known informational notices, never decision/confirmation dialogs.
        painel_aviso = CHROME.page.locator("#ctl00_ContentPlaceHolder1_pnlMensagemFinal")
        aviso = painel_aviso.locator("div.modalAlert").filter(
            has=CHROME.page.locator("#ctl00_ContentPlaceHolder1_btnOkMensagem")
        )
        avisos_permitidos = (
            ("cadastro_fiscal", "Verifique se existem tributos do cadastro fiscal mobiliário em aberto"),
            ("deferimento", "O deferimento não finaliza a solicitação"),
        )

        def aguardar_estado(cnpj=None, timeout=45, pesquisa=False):
            operation = 'aguardar_cliente' if cnpj is not None else 'aguardar_ajax'
            details = {'operation': operation, 'timeout': timeout}
            diagnostics.last_operation = details
            diagnostics.event('DEBUG', 'Operation started', **details)
            start = monotonic()
            confirmado = False
            sem_resultado = False
            ajax_confirmado = False
            desconhecido_registrado = False
            estavel_desde = None
            try:
                while monotonic() - start < timeout:
                    try:
                        estado = CHROME.page.evaluate(
                            """esperado => {
                                const prm = window.Sys?.WebForms?.PageRequestManager?.getInstance();
                                const campo = document.getElementById('ctl00_ContentPlaceHolder1_DadosPessoa_lblCPFCNPJ');
                                const painel = document.getElementById('ctl00_ContentPlaceHolder1_pnlMensagemFinal');
                                const visivel = el => !!el && el.getClientRects().length > 0 &&
                                    getComputedStyle(el).visibility === 'visible';
                                const alerta = document.getElementById('ctl00_AjaxAlertMod1_pnlAjaxAlert');
                                const mensagem = document.getElementById('ctl00_AjaxAlertMod1_lblAjaxAlertMensagem');
                                return {
                                    alerta: visivel(alerta),
                                    semResultado: visivel(alerta) && visivel(mensagem) && mensagem.innerText.trim() === 'Nenhum resultado encontrado para os parâmetros informados.',
                                    idle: document.readyState === 'complete' && !prm?.get_isInAsyncPostBack(),
                                    modal: visivel(painel),
                                    identidade: esperado === null || (visivel(campo) &&
                                        campo.innerText.replace(/\\D/g, '') === esperado)
                                };
                            }""", cnpj
                        )
                    except PlaywrightError as error:
                        if 'execution context was destroyed' not in str(error).lower():
                            raise
                        estavel_desde = None
                        CHROME.page.wait_for_timeout(200)
                        continue

                    if estado['alerta']:
                        estavel_desde = None
                        if pesquisa and estado['semResultado'] and estado['idle'] and not ajax_confirmado:
                            sem_resultado = True
                            botao = CHROME.page.locator('#ctl00_AjaxAlertMod1_pnlAjaxAlert #ctl00_AjaxAlertMod1_btnAjaxAlertOk')
                            try:
                                botao.click(timeout=3000)
                            except PlaywrightTimeoutError:
                                if CHROME.page.locator('#ctl00_AjaxAlertMod1_pnlAjaxAlert').is_visible():
                                    raise
                            ajax_confirmado = True
                            diagnostics.event('INFO', 'Client search returned no results; alert acknowledged')
                        elif not (pesquisa and estado['semResultado']) and not desconhecido_registrado:
                            diagnostics.event('WARNING', 'Unknown AJAX alert; awaiting manual confirmation')
                            desconhecido_registrado = True
                    elif estado['modal']:
                        estavel_desde = None
                        if estado['idle'] and not confirmado:
                            tipo_aviso = next((tipo for tipo, trecho in avisos_permitidos
                                               if aviso.filter(has_text=trecho).is_visible()), None)
                            if tipo_aviso is not None:
                                try:
                                    aviso.locator("#ctl00_ContentPlaceHolder1_btnOkMensagem").click(timeout=3000)
                                    confirmado = True
                                    diagnostics.event('INFO', 'Fiscal notice confirmation sent', notice_type=tipo_aviso)
                                except PlaywrightTimeoutError:
                                    if aviso.filter(has_text=dict(avisos_permitidos)[tipo_aviso]).is_visible():
                                        raise
                                    confirmado = True
                                    diagnostics.event('INFO', 'Fiscal notice disappeared during click')
                            else:
                                # Unknown notices require human review, not blind confirmation.
                                if not desconhecido_registrado:
                                    diagnostics.event('WARNING', 'Unknown informational panel; awaiting manual confirmation')
                                    desconhecido_registrado = True
                    elif estado['idle']:
                        if confirmado:
                            diagnostics.event('INFO', 'Fiscal notice closed and postback completed')
                            confirmado = False
                        if estado['identidade']:
                            if estavel_desde is None:
                                estavel_desde = monotonic()
                            elif monotonic() - estavel_desde >= 0.6:
                                diagnostics.event('DEBUG', 'Operation finished',
                                                  elapsed_ms=round((monotonic()-start)*1000), **details)
                                return not sem_resultado
                        else:
                            estavel_desde = None
                    else:
                        estavel_desde = None
                    CHROME.page.wait_for_timeout(200)
                raise PlaywrightTimeoutError(f'Timeout {timeout * 1000}ms exceeded')
            except Exception as error:
                diagnostics.capture(error, CHROME.page)
                raise

        def aguardar_cliente(cnpj):
            aguardar_estado(cnpj)

        def aguardar_ajax(pesquisa=False):
            return aguardar_estado(pesquisa=pesquisa)

        def ler_solicitacoes(cnpj):
            aguardar_cliente(cnpj)
            lista = read_requests(CHROME.page)
            diagnostics.event('INFO', 'Requests read', request_count=len(lista))
            return lista

        log('Navegador inicializado com sucesso.')

        # ----------------------------------------------------
        # LOGIN MANUAL
        # ----------------------------------------------------


        try:

            CHROME.click('//*[@id="ctl00_ContentPlaceHolder1_rblTipoLogin_0"]')
            CHROME.click('//*[@id="ctl00_ContentPlaceHolder1_rblTipoPessoa_1"]')

            status('Aguardando login')
            log('Aguardando realização do login manual...')

            CHROME.require_element('//*[@id="ctl00_ContentPlaceHolder1_DadosPessoa_lblCPFCNPJ"]', timeout=300)

        except Exception:

            raise RuntimeError('Tempo excedido para realização de login, tente novamente.')

        log('Login identificado com sucesso.')

        # ----------------------------------------------------
        # PERCORRE OS CLIENTES
        # ----------------------------------------------------

        total = len(df)
        concluidos = 0
        falhas = 0
        nao_encontrados = 0

        for index, row in df.iterrows():
            diagnostics.context = {'client_index': int(index) + 1, 'total_clients': total}
            diagnostics.event('INFO', 'Client started')

            inicio_cliente = len(relatorio)
            for tentativa in (1, 2):
                diagnostics.context = {'client_index': int(index) + 1, 'total_clients': total, 'attempt': tentativa}
                try:
                    razao_social = str(row.iloc[0]).strip()
                    cnpj = (
                        str(row.iloc[1])
                        .strip()
                        .replace('/', '')
                        .replace('.', '')
                        .replace('-', '')
                    )

                    log('')
                    log('=' * 55)
                    log(f'CLIENTE {index + 1}/{total}')
                    log(f'Razão Social: {razao_social}')
                    log(f'CNPJ/CPF: {cnpj}')
                    log('=' * 55)

                    status(f'Buscando informações do cliente {index + 1} de {total}...')

                    # ------------------------------------------------
                    # PESQUISA E SELEÇÃO DO CLIENTE
                    # ------------------------------------------------

                    log('Clicando em Alterar Empreendedor.')

                    CHROME.click('//*[@id="ctl00_ContentPlaceHolder1_lnkAlterarEmpreendedor"]', timeout=15)

                    CHROME.require_element('//*[@id="ctl00_ContentPlaceHolder1_UpdateProgress1"]', state='hidden')

                    CHROME.require_element('//*[@id="ctl00_ContentPlaceHolder1_pnlCarteira"]/h2')

                    log(f'Preenchendo pesquisa com CNPJ/CPF: {cnpj}')

                    CHROME.fill('//*[@id="ctl00_ContentPlaceHolder1_txtPesquisa"]', cnpj)

                    log('Clicando em Filtrar.')

                    CHROME.click('//*[@id="ctl00_ContentPlaceHolder1_btnFiltrar"]')
                    if not aguardar_ajax(pesquisa=True):
                        # Close the search dialog if the portal left it open.
                        carteira = CHROME.page.locator('#ctl00_ContentPlaceHolder1_pnlCarteira')
                        if carteira.is_visible():
                            CHROME.click('//*[@id="ctl00_ContentPlaceHolder1_btnCancelar"]')
                            aguardar_ajax()
                            carteira.wait_for(state='hidden', timeout=15000)
                        CHROME.require_element('//*[@id="ctl00_ContentPlaceHolder1_lnkAlterarEmpreendedor"]', state='visible', timeout=15)
                        relatorio.append({
                            'Razão Social': razao_social,
                            'CNPJ/CPF': cnpj,
                            'Situação': 'Cliente não encontrado no Balcão do Empreendedor'
                        })
                        nao_encontrados += 1
                        concluidos += 1
                        diagnostics.event('INFO', 'Client finished', outcome='not_found')
                        log('Cliente não encontrado no Balcão do Empreendedor. Prosseguindo.')
                        break

                    CHROME.require_element('//*[@id="ctl00_ContentPlaceHolder1_UpdateProgress1"]', state='hidden')

                    log('Selecionando cliente.')

                    CHROME.click('//*[@id="ctl00_ContentPlaceHolder1_grdClientes_ctl02_btnSelecionaContadorGrid"]', timeout=60)
                    aguardar_cliente(cnpj)

                    CHROME.require_element('//*[@id="ctl00_ContentPlaceHolder1_UpdateProgress1"]', state='hidden')

                    # Fiscal notices are handled only by aguardar_estado.

                    # ------------------------------------------------
                    # VERIFICAÇÃO DAS ANÁLISES
                    # ------------------------------------------------

                    profile = read_profile(CHROME.page)
                    base = {'Razão Social': razao_social, 'CNPJ/CPF': cnpj,
                            'E-mail': str(row.iloc[2]).strip(), **profile,
                            'Verificação': datetime.now().strftime('%d/%m/%Y %H:%M:%S')}
                    processadas = set()
                    while True:
                        solicitacoes = ler_solicitacoes(cnpj)
                        item = next((i for i in solicitacoes if (i['categoria'], i['solicitacao']) not in processadas), None)
                        if item is None:
                            break
                        key = (item['categoria'], item['solicitacao'])
                        status('Consultando ' + item['categoria'] + '...')
                        CHROME.click('//*[@id="' + item['id'] + '"]', timeout=15)
                        aguardar_ajax()
                        if item['categoria'] == 'Informativos':
                            dados = [read_notice(CHROME.page)]
                        else:
                            CHROME.require_element(XPATH_ANALISES, state='visible', timeout=30)
                            detalhes = read_details(CHROME.page)
                            dados = [{**detalhes, **r} for r in CHROME.execute_js(JS_ANALISAR_INFORMATIVOS)]
                            if not dados:
                                raise RuntimeError('Análise não localizada.')
                        for dado in dados:
                            relatorio.append({**base, 'Solicitação': item['solicitacao'],
                                'Assunto': item['assunto'], 'Categoria': item['categoria'], **dado})
                        if item['categoria'] == 'Informativos':
                            CHROME.click('//*[@id="ctl00_ContentPlaceHolder1_btnVoltar"]', timeout=15)
                        elif CHROME.page.locator('#btnVoltarFlutuante').is_visible():
                            CHROME.click('//*[@id="btnVoltarFlutuante"]')
                        elif CHROME.page.locator('#btnVoltar').is_visible():
                            CHROME.click('//*[@id="btnVoltar"]')
                        else:
                            CHROME.page.go_back(wait_until='domcontentloaded', timeout=45000)
                        aguardar_ajax()
                        aguardar_cliente(cnpj)
                        processadas.add(key)
                    if not processadas:
                        relatorio.append({**base, 'situacao': 'Sem solicitações localizadas'})
                    concluidos += 1
                    diagnostics.event('INFO', 'Client finished')
                    break
                except Exception as erro_cliente:
                    diagnostics.capture(erro_cliente, CHROME.page)
                    if CHROME.page.is_closed() or 'has been closed' in str(erro_cliente).lower():
                        raise
                    del relatorio[inicio_cliente:]
                    if tentativa == 2:
                        falhas += 1
                        relatorio.append({'Razão Social': razao_social, 'CNPJ/CPF': cnpj, 'situacao': 'Consulta incompleta; revisão necessária'})
                    log(f'Cliente {index + 1}: falha na tentativa {tentativa}/2; resultados incompletos descartados.')
                    diagnostics.event('WARNING', 'Client incomplete; attempting recovery')
                    # Return to a known portal screen; never continue from unknown state.
                    try:
                        CHROME.page.goto(enterprising_url, wait_until='domcontentloaded', timeout=45000)
                        aguardar_ajax()
                        CHROME.require_element('//*[@id="ctl00_ContentPlaceHolder1_lnkAlterarEmpreendedor"]', timeout=15)
                    except Exception as recovery_error:
                        diagnostics.capture(recovery_error, CHROME.page)
                        raise RuntimeError('Não foi possível recuperar a sessão com segurança.') from recovery_error

        # ----------------------------------------------------
        # FINALIZAÇÃO
        # ----------------------------------------------------

        log('')
        log('=' * 55)
        log('PROCESSAMENTO CONCLUÍDO.')
        log(f'Clientes concluídos: {concluidos}/{total}; não encontrados: {nao_encontrados}; falhas: {falhas}')
        log('=' * 55)

        fluxo_completo = falhas == 0
        status('Gerando relatório')

    except Exception as erro:

        diagnostics.capture(erro, CHROME.page if CHROME else None)
        log('')
        log('=' * 55)
        log(f'ERRO NA AUTOMAÇÃO: {erro}')
        log('=' * 55)

        status('Erro')

        raise

    
    finally:
        if CHROME:
            CHROME.close()
        diagnostics.event('INFO', 'Collection finished', errors=diagnostics.errors)

    return finish(relatorio, settings, status, diagnostics, fluxo_completo)
