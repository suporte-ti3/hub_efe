import os
import re
import unicodedata
from pathlib import Path

import fitz  # PyMuPDF
import pandas as pd
import tkinter as tk
from rapidfuzz import fuzz, process
from tkinter import filedialog, messagebox, simpledialog, ttk


# =========================
# CONFIGURAÇÕES GERAIS
# =========================
CLIENTES_DIR = r'Z:\Comum\Clientes'
SHEET_NAME = 'IMPOSTOS E OBRIGAÇÕES'
NOME_ARQUIVO_MATCH = 'resultado_match_clientes.xlsx'
NOME_ARQUIVO_RESULTADO_CONSOLIDADO = 'consulta_obrigacoes_consolidado.xlsx'

ABA_ENCONTRADOS = 'Encontrados'
ABA_REVISAR = 'Revisar_Manual'
ABA_NAO_ENCONTRADOS = 'Nao_Encontrados'
NOME_ABA_RESULTADOS = 'Resultados'
NOME_ABA_LOGS = 'Logs'

COLUNA_CLIENTE = 'cliente'
COLUNA_PASTA = 'pasta encontrada'
COLUNAS_MATCH = [
    'cliente',
    'pasta encontrada',
    'score',
    'tipo de match ou motivo de nao encontrado',
]
COLUNAS_RESULTADOS = [
    'cliente',
    'mês.ano',
    'tipo da obrigação',
    'arquivo',
    'período de apuração',
    'data/hora recebimento',
    'número do recibo',
]
COLUNAS_LOGS = ['cliente', 'tipo da obrigação', 'local', 'mensagem']

NOMES_PASTA_OBRIGACOES = {
    'efd': ['EFD CONTRIBUIÇÕES', 'EFD CONTRIBUICAO', 'EFD CONTRIBUICOES'],
    'sped': ['SPED ICMS IPI'],
}
CAMINHO_FIXO_ATE_OBRIGACOES = ['TRIBUTARIO', 'OBRIGAÇÕES ACESSÓRIAS']
PALAVRAS_IRRELEVANTES = {
    'LTDA', 'ME', 'EIRELI', 'S', 'A', 'SA', 'EPP', 'EMPRESA', 'GRUPO', 'HOLDING',
    'INDUSTRIA', 'COMERCIO', 'SERVICOS', 'CONSORTE', 'CONSORCIO', 'DE', 'DA', 'DO', 'DAS', 'DOS'
}

LIMITE_MATCH_AUTOMATICO = 90
LIMITE_REVISAO_MANUAL = 80

MODO_TESTE = False
LIMITE_TESTE = 3

REGEX_MES_ANO = re.compile(r'\d{2}\.\d{4}')
REGEX_ANO = re.compile(r'\d{4}')
REGEX_PERIODO = re.compile(r'(\d{2}/\d{2}/\d{4}\s*a\s*\d{2}/\d{2}/\d{4})', re.IGNORECASE)
REGEX_DATA = re.compile(r'\d{2}/\d{2}/\d{4}')
REGEX_HORA = re.compile(r'\d{2}:\d{2}:\d{2}')
REGEX_RECIBO = re.compile(r'([A-F0-9]{2}(?:\.[A-F0-9]{2}){8,80}-\d+)')

UI = None


# =========================
# UI DE FEEDBACK
# =========================
class ProgressUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title('Consulta de Obrigações')
        self.root.geometry('900x520')
        self.root.minsize(700, 420)

        frame = ttk.Frame(self.root, padding=10)
        frame.pack(fill='both', expand=True)

        self.label_status = ttk.Label(frame, text='Preparando...', font=('Segoe UI', 10, 'bold'))
        self.label_status.pack(anchor='w', pady=(0, 8))

        self.progress = ttk.Progressbar(frame, orient='horizontal', mode='determinate')
        self.progress.pack(fill='x', pady=(0, 8))

        self.label_progress = ttk.Label(frame, text='0 / 0')
        self.label_progress.pack(anchor='w', pady=(0, 8))

        self.text = tk.Text(frame, wrap='word', height=20)
        self.text.pack(fill='both', expand=True, side='left')

        scroll = ttk.Scrollbar(frame, orient='vertical', command=self.text.yview)
        scroll.pack(side='right', fill='y')
        self.text.configure(yscrollcommand=scroll.set)
        self.update()

    def update(self):
        self.root.update_idletasks()
        self.root.update()

    def log(self, mensagem: str):
        self.text.insert('end', f'{mensagem}\n')
        self.text.see('end')
        self.update()

    def set_status(self, mensagem: str):
        self.label_status.config(text=mensagem)
        self.update()

    def set_progress(self, atual: int, total: int):
        total = max(total, 1)
        self.progress['maximum'] = total
        self.progress['value'] = atual
        self.label_progress.config(text=f'{atual} / {total}')
        self.update()

    def finalizar(self, mensagem='Processo concluído.'):
        self.set_status(mensagem)
        self.log(mensagem)


# =========================
# HELPERS GERAIS
# =========================
def log(mensagem: str):
    if UI:
        UI.log(mensagem)


def set_status(mensagem: str):
    if UI:
        UI.set_status(mensagem)


def set_progress(atual: int, total: int):
    if UI:
        UI.set_progress(atual, total)


def criar_root_oculta():
    root = tk.Tk()
    root.withdraw()
    root.attributes('-topmost', True)
    return root


def selecionar_arquivo(titulo: str, filetypes) -> str:
    root = criar_root_oculta()
    caminho = filedialog.askopenfilename(title=titulo, filetypes=filetypes, parent=root)
    root.destroy()
    if not caminho:
        raise SystemExit('Nenhuma planilha de consulta foi selecionada.')
    return caminho


def selecionar_pasta(titulo: str, erro_cancelamento: str) -> str:
    root = criar_root_oculta()
    pasta = filedialog.askdirectory(title=titulo, parent=root)
    root.destroy()
    if not pasta:
        raise SystemExit(erro_cancelamento)
    return pasta


def selecionar_anos_consulta() -> list[str]:
    root = criar_root_oculta()
    entrada = simpledialog.askstring(
        'Ano(s) da consulta',
        'Digite o ano ou intervalo de anos.\nExemplos:\n2026\n2025-2026\n2024-2026',
        parent=root,
    )
    root.destroy()

    if not entrada:
        raise SystemExit('Nenhum ano foi informado.')

    entrada = str(entrada).strip().replace(' ', '')
    if re.fullmatch(r'\d{4}', entrada):
        return [entrada]
    if re.fullmatch(r'\d{4}-\d{4}', entrada):
        ano_inicial, ano_final = map(int, entrada.split('-'))
        if ano_inicial > ano_final:
            raise SystemExit('Intervalo de anos inválido. O ano inicial não pode ser maior que o ano final.')
        return [str(ano) for ano in range(ano_inicial, ano_final + 1)]

    raise SystemExit('Formato inválido. Use, por exemplo: 2026 ou 2024-2026.')


def criar_popup_confirmacao(cliente: str, pasta_encontrada: str) -> bool:
    root = criar_root_oculta()
    resposta = messagebox.askyesno(
        'Confirmar cliente da aba Revisar_Manual',
        f'Cliente:\n{cliente}\n\nPasta encontrada:\n{pasta_encontrada}\n\nDeseja confirmar este cliente para processamento?',
        parent=root,
    )
    root.destroy()
    return resposta


def normalizar_espacos(texto: str) -> str:
    return re.sub(r'\s+', ' ', str(texto)).strip()


def remover_acentos(texto: str) -> str:
    texto = unicodedata.normalize('NFKD', str(texto))
    return ''.join(c for c in texto if not unicodedata.combining(c))


def normalizar_nome(nome: str) -> str:
    if pd.isna(nome) or not str(nome).strip():
        return ''
    nome = re.sub(r'[^A-Z0-9]', ' ', remover_acentos(str(nome).strip().upper()))
    return ' '.join(parte for parte in nome.split() if parte not in PALAVRAS_IRRELEVANTES)


def normalizar_texto_comparacao(texto: str) -> str:
    return normalizar_espacos(remover_acentos(str(texto or '').strip().upper()))


def listar_subpastas(caminho: Path) -> list[Path]:
    return sorted([p for p in caminho.iterdir() if p.is_dir()], key=lambda x: x.name) if caminho.is_dir() else []


def listar_pdfs_recibo(caminho: Path) -> list[Path]:
    if not caminho.is_dir():
        return []
    return sorted(
        [p for p in caminho.iterdir() if p.is_file() and p.suffix.lower() == '.pdf' and 'recibo' in p.name.lower()],
        key=lambda x: x.name,
    )


def mes_ano_pertence_aos_anos(nome_pasta: str, anos_desejados: list[str]) -> bool:
    nome = str(nome_pasta).strip()
    return bool(REGEX_MES_ANO.fullmatch(nome) and nome.split('.')[1] in anos_desejados)


def obter_pasta_saida_resultados(pasta_base_resultados: str) -> Path:
    pasta_saida = Path(pasta_base_resultados).resolve() / 'consulta obrigações'
    pasta_saida.mkdir(parents=True, exist_ok=True)
    return pasta_saida


def criar_registro_match(cliente, pasta_encontrada, score, descricao):
    return {
        'cliente': cliente,
        'pasta encontrada': pasta_encontrada,
        'score': score,
        'tipo de match ou motivo de nao encontrado': descricao,
    }


def adicionar_log(logs: list, cliente: str, tipo_obrigacao: str, local: str, mensagem: str):
    logs.append({
        'cliente': cliente,
        'tipo da obrigação': tipo_obrigacao,
        'local': local,
        'mensagem': mensagem,
    })


def adicionar_resultado(resultados: list, cliente: str, mes_ano: str, tipo_obrigacao: str, arquivo_idx: int, dados_pdf: dict):
    resultados.append({
        'cliente': cliente,
        'mês.ano': mes_ano,
        'tipo da obrigação': tipo_obrigacao,
        'arquivo': arquivo_idx,
        'período de apuração': dados_pdf.get('periodo de apuração', ''),
        'data/hora recebimento': dados_pdf.get('data/hora recebimento', ''),
        'número do recibo': dados_pdf.get('número do recibo', ''),
    })


# =========================
# ETAPA 1 - GERAÇÃO DO MATCH
# =========================
def carregar_clientes_excel(arquivo_excel: str) -> list:
    return pd.read_excel(arquivo_excel, sheet_name=SHEET_NAME)['EMPRESA'].tolist()


def processar_pastas(clientes: list[str]) -> list[dict]:
    return [
        {'pasta_original': pasta, 'pasta_normalizada': pasta_norm}
        for pasta in clientes
        if (pasta_norm := normalizar_nome(pasta))
    ]


def tentar_match_inclusao(cliente: str, cliente_norm: str, pastas_processadas: list[dict], inverso=False):
    descricao = 'MATCH PARCIAL (pasta dentro do cliente)' if inverso else 'MATCH PARCIAL (cliente dentro da pasta)'
    for item in pastas_processadas:
        pasta_norm = item['pasta_normalizada']
        if (pasta_norm in cliente_norm) if inverso else (cliente_norm in pasta_norm):
            return True, criar_registro_match(cliente, item['pasta_original'], 100, descricao)
    return False, None


def tentar_match_similaridade(cliente: str, cliente_norm: str, pastas_processadas: list[dict]):
    lista_pastas_normalizadas = [p['pasta_normalizada'] for p in pastas_processadas]
    melhor_resultado = process.extractOne(cliente_norm, lista_pastas_normalizadas, scorer=fuzz.token_set_ratio)

    if not melhor_resultado:
        return 'nao_encontrado', criar_registro_match(cliente, '', '', 'Nenhum resultado de similaridade')

    _, score, indice = melhor_resultado
    melhor_pasta = pastas_processadas[indice]['pasta_original']

    if score >= LIMITE_MATCH_AUTOMATICO:
        status, descricao = 'encontrado', 'SIMILARIDADE AUTOMÁTICA'
    elif score >= LIMITE_REVISAO_MANUAL:
        status, descricao = 'revisar', 'REVISAR MANUALMENTE'
    else:
        status, descricao = 'nao_encontrado', f'Similaridade abaixo do limite ({score})'

    return status, criar_registro_match(cliente, melhor_pasta, score, descricao)


def processar_cliente_match(cliente: str, pastas_processadas: list[dict]):
    cliente_norm = normalizar_nome(cliente)
    if not cliente_norm:
        return 'nao_encontrado', criar_registro_match(cliente, '', '', 'Nome vazio ou inválido')

    for inverso in (False, True):
        encontrou, registro = tentar_match_inclusao(cliente, cliente_norm, pastas_processadas, inverso=inverso)
        if encontrou:
            return 'encontrado', registro

    return tentar_match_similaridade(cliente, cliente_norm, pastas_processadas)


def processar_todos_clientes_match(array_clientes: list, pastas_processadas: list[dict]):
    grupos = {'encontrado': [], 'revisar': [], 'nao_encontrado': []}
    total = len(array_clientes)

    for i, cliente in enumerate(array_clientes, start=1):
        status, registro = processar_cliente_match(cliente, pastas_processadas)
        grupos[status].append(registro)

        if status == 'encontrado':
            log(f"Cliente encontrado: {registro['cliente']} -> Pasta: {registro['pasta encontrada']} [{registro['tipo de match ou motivo de nao encontrado']}]")
        elif status == 'revisar':
            log(f"Possível match: {registro['cliente']} -> Pasta: {registro['pasta encontrada']} [REVISAR {registro['score']}]")
        else:
            log(f"Cliente não encontrado: {registro['cliente']} [{registro['tipo de match ou motivo de nao encontrado']}]")

        set_status('Gerando arquivo de match...')
        set_progress(i, total)

    return grupos['encontrado'], grupos['revisar'], grupos['nao_encontrado']


def exportar_excel(caminho_saida: Path, abas: dict[str, tuple[list, list[str]]]):
    with pd.ExcelWriter(caminho_saida, engine='openpyxl') as writer:
        for nome_aba, (linhas, colunas) in abas.items():
            pd.DataFrame(linhas, columns=colunas).to_excel(writer, sheet_name=nome_aba, index=False)
    return caminho_saida


def exportar_match(arquivo_saida: str, encontrados: list, revisar_manual: list, nao_encontrados: list):
    caminho = Path(arquivo_saida)
    exportar_excel(
        caminho,
        {
            ABA_ENCONTRADOS: (encontrados, COLUNAS_MATCH),
            ABA_REVISAR: (revisar_manual, COLUNAS_MATCH),
            ABA_NAO_ENCONTRADOS: (nao_encontrados, COLUNAS_MATCH),
        },
    )
    return (
        pd.DataFrame(encontrados, columns=COLUNAS_MATCH),
        pd.DataFrame(revisar_manual, columns=COLUNAS_MATCH),
        pd.DataFrame(nao_encontrados, columns=COLUNAS_MATCH),
    )


def gerar_arquivo_match(arquivo_excel: str, arquivo_match: str):
    pastas_processadas = processar_pastas(os.listdir(CLIENTES_DIR))
    array_clientes = carregar_clientes_excel(arquivo_excel)
    encontrados, revisar_manual, nao_encontrados = processar_todos_clientes_match(array_clientes, pastas_processadas)
    df_encontrados, df_revisar, df_nao_encontrados = exportar_match(arquivo_match, encontrados, revisar_manual, nao_encontrados)

    log('=' * 50)
    log(f'Planilha de consulta: {arquivo_excel}')
    log(f'Total de clientes na consulta: {len(array_clientes)}')
    log(f'Total de clientes encontrados automaticamente: {len(df_encontrados)}')
    log(f'Total para revisão manual: {len(df_revisar)}')
    log(f'Total não encontrados: {len(df_nao_encontrados)}')
    log(f'Arquivo de match salvo em: {arquivo_match}')
    log('=' * 50)
    return arquivo_match


# =========================
# ETAPA 2 - LEITURA DOS PDFs
# =========================
def ler_blocos_pdf(caminho_pdf: Path) -> list[dict]:
    blocos_saida = []
    with fitz.open(caminho_pdf) as doc:
        for num_pagina, pagina in enumerate(doc, start=1):
            for x0, y0, x1, y1, texto, *_ in pagina.get_text('blocks'):
                if texto and texto.strip():
                    blocos_saida.append({
                        'pagina': num_pagina,
                        'x0': x0,
                        'y0': y0,
                        'x1': x1,
                        'y1': y1,
                        'texto': texto.strip(),
                    })
    return blocos_saida


def limpar_numero_recibo(valor: str) -> str:
    return re.sub(r'[^A-Z0-9.\-]', '', str(valor).upper()).strip('.-')


def localizar_bloco_por_textos(blocos: list[dict], textos: list[str]):
    textos = [t.upper() for t in textos]
    for bloco in blocos:
        texto = normalizar_espacos(bloco['texto']).upper()
        if any(t in texto for t in textos):
            return bloco
    return None


def extrair_periodo_apuracao(caminho_pdf: Path) -> str:
    for bloco in sorted(ler_blocos_pdf(caminho_pdf), key=lambda b: (b['pagina'], b['y0'], b['x0'])):
        if match := REGEX_PERIODO.search(normalizar_espacos(bloco['texto'])):
            return normalizar_espacos(match.group(1))
    return ''


def extrair_data_hora_recebimento(caminho_pdf: Path) -> str:
    blocos = ler_blocos_pdf(caminho_pdf)
    bloco_receptor = localizar_bloco_por_textos(blocos, ['AGENTE RECEPTOR SERPRO', 'ESCRITURAÇÃO RECEBIDA VIA INTERNET'])
    if not bloco_receptor:
        return ''

    candidatos = []
    for bloco in blocos:
        if bloco['pagina'] != bloco_receptor['pagina']:
            continue
        texto = normalizar_espacos(bloco['texto'])
        if REGEX_DATA.search(texto) or REGEX_HORA.search(texto):
            score = abs(bloco['y0'] - bloco_receptor['y0']) + abs(bloco['x0'] - bloco_receptor['x0']) / 10
            candidatos.append((score, texto))

    data = hora = ''
    for _, texto in sorted(candidatos, key=lambda x: x[0]):
        if not data and (m := REGEX_DATA.search(texto)):
            data = m.group(0)
        if not hora and (m := REGEX_HORA.search(texto)):
            hora = m.group(0)
        if data and hora:
            return f'{data} às {hora}'

    return ''


def extrair_numero_recibo(caminho_pdf: Path) -> str:
    blocos = ler_blocos_pdf(caminho_pdf)
    bloco_rotulo = localizar_bloco_por_textos(blocos, ['NÚMERO DO RECIBO', 'NUMERO DO RECIBO'])

    if bloco_rotulo:
        candidatos = []
        for bloco in blocos:
            if bloco['pagina'] != bloco_rotulo['pagina']:
                continue
            texto = normalizar_espacos(bloco['texto'])
            texto_upper = texto.upper()
            if 'NÚMERO DO RECIBO' in texto_upper or 'NUMERO DO RECIBO' in texto_upper:
                continue
            if bloco['y0'] >= bloco_rotulo['y0'] - 5 and abs(bloco['x0'] - bloco_rotulo['x0']) < 260:
                texto_limpo = limpar_numero_recibo(texto)
                if '.' in texto_limpo and '-' in texto_limpo:
                    candidatos.append((abs(bloco['y0'] - bloco_rotulo['y1']), texto_limpo))

        for _, texto in sorted(candidatos, key=lambda x: x[0]):
            if match := REGEX_RECIBO.search(texto):
                return match.group(1)

        if match := REGEX_RECIBO.search(''.join(texto for _, texto in candidatos)):
            return match.group(1)

    with fitz.open(caminho_pdf) as doc:
        if not doc:
            return ''

        pagina = doc[0]
        rect = pagina.rect
        texto_area = limpar_numero_recibo(
            pagina.get_text('text', clip=fitz.Rect(0, rect.height * 0.72, rect.width * 0.48, rect.height * 0.98))
        )
        if match := REGEX_RECIBO.search(texto_area):
            return match.group(1)

        texto_total = limpar_numero_recibo('\n'.join(p.get_text('text') for p in doc))
        if match := REGEX_RECIBO.search(texto_total):
            return match.group(1)

    return ''


def extrair_dados_pdf(caminho_pdf: Path) -> dict:
    return {
        'periodo de apuração': extrair_periodo_apuracao(caminho_pdf),
        'data/hora recebimento': extrair_data_hora_recebimento(caminho_pdf),
        'número do recibo': extrair_numero_recibo(caminho_pdf),
    }


def carregar_abas_match(caminho_match: str):
    return (
        pd.read_excel(caminho_match, sheet_name=ABA_ENCONTRADOS),
        pd.read_excel(caminho_match, sheet_name=ABA_REVISAR),
    )


def montar_lista_clientes_processar(df_encontrados: pd.DataFrame, df_revisar: pd.DataFrame) -> list[dict]:
    clientes = []

    for origem, df in [('Encontrados', df_encontrados), ('Revisar_Manual', df_revisar)]:
        for _, row in df.iterrows():
            cliente = str(row.get(COLUNA_CLIENTE, '')).strip()
            pasta = str(row.get(COLUNA_PASTA, '')).strip()
            if not cliente or not pasta or pasta.lower() == 'nan':
                continue
            if origem == 'Revisar_Manual' and not criar_popup_confirmacao(cliente, pasta):
                continue
            clientes.append({'cliente': cliente, 'pasta_cliente': pasta, 'origem_match': origem})

    return clientes


def localizar_pasta_obrigacao(pasta_cliente: str, tipo_obrigacao: str):
    base_obrigacoes = Path(pasta_cliente, *CAMINHO_FIXO_ATE_OBRIGACOES)
    if not base_obrigacoes.is_dir():
        return None

    candidatos = {normalizar_texto_comparacao(nome) for nome in NOMES_PASTA_OBRIGACOES.get(tipo_obrigacao, [])}
    for subpasta in listar_subpastas(base_obrigacoes):
        if normalizar_texto_comparacao(subpasta.name) in candidatos:
            return subpasta
    return None


def localizar_subpastas_mes_ano(pasta_inicial: Path, anos_desejados: list[str], profundidade_max: int) -> list[Path]:
    encontrados = []

    def _buscar(pasta_atual: Path, profundidade: int):
        if profundidade > profundidade_max:
            return
        for subpasta in listar_subpastas(pasta_atual):
            if mes_ano_pertence_aos_anos(subpasta.name, anos_desejados):
                encontrados.append(subpasta)
            _buscar(subpasta, profundidade + 1)

    _buscar(pasta_inicial, 0)
    vistos = set()
    unicos = []
    for pasta in sorted(encontrados, key=lambda p: str(p)):
        chave = str(pasta).lower()
        if chave not in vistos:
            vistos.add(chave)
            unicos.append(pasta)
    return unicos


def obter_pastas_mes(base_obrigacao: Path, cliente: str, tipo_obrigacao: str, logs: list, anos_desejados: list[str]) -> list[Path]:
    if not base_obrigacao.exists():
        return []

    subpastas_raiz = listar_subpastas(base_obrigacao)
    if not subpastas_raiz:
        adicionar_log(logs, cliente, tipo_obrigacao, str(base_obrigacao), 'Nenhuma subpasta encontrada dentro da obrigação.')
        return []

    pastas_mes = []
    encontrou_pasta_ano = False
    encontrou_pasta_mes_direta = False

    for subpasta in subpastas_raiz:
        nome = subpasta.name.strip()

        if mes_ano_pertence_aos_anos(nome, anos_desejados):
            encontrou_pasta_mes_direta = True
            pastas_mes.append(subpasta)
            pastas_mes.extend(localizar_subpastas_mes_ano(subpasta, anos_desejados, profundidade_max=2))
            continue

        if not REGEX_ANO.fullmatch(nome) or nome not in anos_desejados:
            continue

        encontrou_pasta_ano = True
        meses_diretos = listar_subpastas(subpasta)
        if not meses_diretos:
            adicionar_log(logs, cliente, tipo_obrigacao, str(subpasta), 'Nenhuma pasta de mês encontrada dentro do ano.')
            continue

        encontrou_mes_valido = False
        for pasta_mes in meses_diretos:
            if mes_ano_pertence_aos_anos(pasta_mes.name, anos_desejados):
                encontrou_mes_valido = True
                pastas_mes.append(pasta_mes)
                pastas_mes.extend(localizar_subpastas_mes_ano(pasta_mes, anos_desejados, profundidade_max=2))
            else:
                recursivas = localizar_subpastas_mes_ano(pasta_mes, anos_desejados, profundidade_max=2)
                if recursivas:
                    encontrou_mes_valido = True
                    pastas_mes.extend(recursivas)

        if not encontrou_mes_valido:
            adicionar_log(
                logs,
                cliente,
                tipo_obrigacao,
                str(subpasta),
                f"Nenhuma pasta de mês válida dos anos {', '.join(anos_desejados)} foi encontrada dentro do ano.",
            )

    if not pastas_mes:
        mensagem = (
            f"Foram encontradas pastas de ano, mas nenhuma pasta de mês válida dos anos {', '.join(anos_desejados)}."
            if encontrou_pasta_ano else
            f"Não foram encontradas pastas de ano nem pastas diretas no formato mês.ano para os anos {', '.join(anos_desejados)}."
        )
        if encontrou_pasta_ano or not encontrou_pasta_mes_direta:
            adicionar_log(logs, cliente, tipo_obrigacao, str(base_obrigacao), mensagem)

    vistos = set()
    unicas = []
    for pasta in sorted(pastas_mes, key=lambda p: str(p)):
        chave = str(pasta).lower()
        if chave not in vistos:
            vistos.add(chave)
            unicas.append(pasta)
    return unicas


def localizar_pastas_com_recibo(pasta_inicial: Path, profundidade_max: int = 2) -> list[Path]:
    candidatas = []

    def _buscar(pasta_atual: Path, profundidade: int):
        if profundidade > profundidade_max:
            return
        if listar_pdfs_recibo(pasta_atual):
            candidatas.append(pasta_atual)
        for subpasta in listar_subpastas(pasta_atual):
            _buscar(subpasta, profundidade + 1)

    _buscar(pasta_inicial, 0)
    vistos = set()
    unicas = []
    for pasta in candidatas:
        chave = str(pasta).lower()
        if chave not in vistos:
            vistos.add(chave)
            unicas.append(pasta)
    return unicas


def registrar_campos_pdf_ausentes(logs: list, cliente: str, tipo_obrigacao: str, pdf_path: Path, dados_pdf: dict):
    for campo, mensagem in {
        'periodo de apuração': 'Período de apuração não encontrado no PDF.',
        'data/hora recebimento': 'Data/hora de recebimento não encontrada no PDF.',
        'número do recibo': 'Número do recibo não encontrado no PDF.',
    }.items():
        if not dados_pdf[campo]:
            adicionar_log(logs, cliente, tipo_obrigacao, str(pdf_path), mensagem)


def processar_obrigacao(cliente: str, pasta_cliente: str, tipo_obrigacao: str, resultados: list, logs: list, anos_desejados: list[str]):
    base_obrigacao = localizar_pasta_obrigacao(pasta_cliente, tipo_obrigacao)
    if base_obrigacao is None:
        nomes_aceitos = ' | '.join(NOMES_PASTA_OBRIGACOES.get(tipo_obrigacao, []))
        local_base = str(Path(pasta_cliente, *CAMINHO_FIXO_ATE_OBRIGACOES))
        adicionar_log(logs, cliente, tipo_obrigacao, local_base, f'Pasta da obrigação não encontrada. Nomes aceitos: {nomes_aceitos}')
        return

    pastas_mes = obter_pastas_mes(base_obrigacao, cliente, tipo_obrigacao, logs, anos_desejados)
    if not pastas_mes:
        adicionar_log(logs, cliente, tipo_obrigacao, str(base_obrigacao), f"Nenhuma pasta de mês utilizável foi encontrada para os anos {', '.join(anos_desejados)}.")
        return

    encontrou_algum_pdf = False
    for pasta_mes in pastas_mes:
        pastas_com_recibo = localizar_pastas_com_recibo(pasta_mes, profundidade_max=2)
        if not pastas_com_recibo:
            adicionar_log(logs, cliente, tipo_obrigacao, str(pasta_mes), "Nenhum arquivo PDF com 'recibo' no nome foi encontrado nesta pasta nem em subpastas próximas.")
            continue

        for pasta_pdf in pastas_com_recibo:
            pdfs_recibo = listar_pdfs_recibo(pasta_pdf)
            if not pdfs_recibo:
                continue

            encontrou_algum_pdf = True
            for idx, pdf_path in enumerate(pdfs_recibo, start=1):
                try:
                    dados_pdf = extrair_dados_pdf(pdf_path)
                    registrar_campos_pdf_ausentes(logs, cliente, tipo_obrigacao, pdf_path, dados_pdf)
                    adicionar_resultado(resultados, cliente, pasta_mes.name, tipo_obrigacao, idx, dados_pdf)
                except Exception as e:
                    adicionar_log(logs, cliente, tipo_obrigacao, str(pdf_path), f'Erro ao processar PDF: {e}')

    if not encontrou_algum_pdf:
        adicionar_log(logs, cliente, tipo_obrigacao, str(base_obrigacao), f"Nenhum PDF de recibo foi encontrado em nenhuma pasta da obrigação para os anos {', '.join(anos_desejados)}.")


def processar_cliente_recibos(item_cliente: dict, resultados_gerais: list, logs_gerais: list, anos_desejados: list[str]):
    cliente = item_cliente['cliente']
    pasta_cliente = Path(CLIENTES_DIR) / item_cliente['pasta_cliente']
    ini_resultados, ini_logs = len(resultados_gerais), len(logs_gerais)

    log(f'Cliente: {cliente}')
    log(f"Pasta no match: {item_cliente['pasta_cliente']}")
    log(f'Caminho montado: {pasta_cliente}')
    log(f'Existe? {pasta_cliente.exists()}')

    if not pasta_cliente.exists():
        adicionar_log(logs_gerais, cliente, '', str(pasta_cliente), 'A pasta do cliente vinda do arquivo de match não existe.')
        return len(resultados_gerais) - ini_resultados, len(logs_gerais) - ini_logs

    for tipo_obrigacao in ('efd', 'sped'):
        processar_obrigacao(cliente, str(pasta_cliente), tipo_obrigacao, resultados_gerais, logs_gerais, anos_desejados)

    return len(resultados_gerais) - ini_resultados, len(logs_gerais) - ini_logs


def exportar_excel_consolidado(resultados: list, logs: list, pasta_saida: Path):
    return exportar_excel(
        pasta_saida / NOME_ARQUIVO_RESULTADO_CONSOLIDADO,
        {
            NOME_ABA_RESULTADOS: (resultados, COLUNAS_RESULTADOS),
            NOME_ABA_LOGS: (logs, COLUNAS_LOGS),
        },
    )


# =========================
# MAIN
# =========================
def main():
    global UI
    UI = ProgressUI()

    try:
        set_status('Aguardando seleção de arquivos...')
        log('Selecione os caminhos necessários para iniciar o processo.')

        arquivo_excel = selecionar_arquivo(
            'Selecione a planilha de consulta',
            [('Arquivos Excel', '*.xlsx *.xlsm *.xls'), ('Todos os arquivos', '*.*')],
        )
        pasta_match = selecionar_pasta('Selecione a pasta onde o arquivo de match será salvo', 'Nenhuma pasta para salvar o match foi selecionada.')
        pasta_base_resultados = selecionar_pasta(
            "Selecione a pasta onde será criada a pasta 'consulta obrigações'",
            'Nenhuma pasta para os resultados foi selecionada.',
        )
        anos_desejados = selecionar_anos_consulta()

        arquivo_match = str(Path(pasta_match) / NOME_ARQUIVO_MATCH)
        pasta_saida = obter_pasta_saida_resultados(pasta_base_resultados)

        log(f'Planilha de consulta selecionada: {arquivo_excel}')
        log(f'Pasta para salvar o match: {pasta_match}')
        log(f'Pasta base de resultados: {pasta_base_resultados}')
        log(f'Pasta final de resultados: {pasta_saida}')
        log(f"Anos selecionados: {', '.join(anos_desejados)}")

        set_status('Gerando arquivo de match...')
        caminho_match = gerar_arquivo_match(arquivo_excel, arquivo_match)

        set_status('Lendo match gerado...')
        log('Lendo match gerado e processando recibos...')

        df_encontrados, df_revisar = carregar_abas_match(caminho_match)
        clientes_processar = montar_lista_clientes_processar(df_encontrados, df_revisar)
        if MODO_TESTE:
            clientes_processar = clientes_processar[:LIMITE_TESTE]

        total_clientes = len(clientes_processar)
        resultados_gerais, logs_gerais = [], []

        log(f'Total de clientes aprovados para processamento: {total_clientes}')

        for i, item_cliente in enumerate(clientes_processar, start=1):
            cliente = item_cliente['cliente']
            set_status(f'Processando cliente {i} de {total_clientes}')
            set_progress(i, total_clientes)

            log('')
            log(f"Processando cliente: {cliente} | origem: {item_cliente['origem_match']}")

            try:
                qtd_resultados, qtd_logs = processar_cliente_recibos(item_cliente, resultados_gerais, logs_gerais, anos_desejados)
                log(f'Cliente concluído: {cliente} | resultados adicionados: {qtd_resultados} | logs adicionados: {qtd_logs}')
            except Exception as e:
                adicionar_log(logs_gerais, cliente, '', '', f'Erro geral ao processar cliente: {e}')
                log(f'Erro geral ao processar cliente {cliente}: {e}')

        set_status('Gerando arquivo consolidado...')
        caminho_saida = exportar_excel_consolidado(resultados_gerais, logs_gerais, pasta_saida)
        log('')
        log(f'Arquivo consolidado gerado: {caminho_saida}')
        log(f'Total de linhas na aba {NOME_ABA_RESULTADOS}: {len(resultados_gerais)}')
        log(f'Total de linhas na aba {NOME_ABA_LOGS}: {len(logs_gerais)}')

        set_progress(total_clientes, total_clientes)
        UI.finalizar('Processo concluído com sucesso.')

    except SystemExit as e:
        UI.finalizar(str(e))
    except Exception as e:
        UI.finalizar(f'Erro inesperado: {e}')

    UI.root.mainloop()


if __name__ == '__main__':
    main()
