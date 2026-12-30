"""
Robô Econet ICMS-ST + IPI + PIS/COFINS - versão V11

Modo recomendado:
1) Abra o Chrome com o .bat CDP.
2) Faça login manualmente na Econet, resolvendo captcha/MFA.
3) Rode este script. Ele tenta abrir diretamente a tela interna:
   https://app.econeteditora.com.br/app/lista-st

Esta versão NÃO usa a busca geral do topo do site. Ela trabalha na tela/iframe
lista-st e usa seletores da própria tela de ICMS Substituição Tributária.

V11:
- considera São Paulo como origem e pesquisa todos os Estados como destino;
- coleta todos os segmentos retornados pela Lista ST, sem lista fixa;
- coleta a alíquota de IPI da linha exata do NCM pesquisado;
- consulta PIS/COFINS e coleta os regimes cumulativo e não cumulativo.
"""

from __future__ import annotations

import argparse
import re
import sys
import time
import traceback
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Optional

from openpyxl import Workbook, load_workbook
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

APP_URL = "https://app.econeteditora.com.br/app/lista-st"
PIS_COFINS_URL = "https://www.econeteditora.com.br/pis_cofins/index.php?form[a]=0"
UF_ORIGEM = "SP"

UFS_PADRAO = [
    "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS",
    "MG", "PA", "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC",
    "SP", "SE", "TO",
]


ESTADOS_POR_UF = {
    "AC": "Acre - AC",
    "AL": "Alagoas - AL",
    "AP": "Amapá - AP",
    "AM": "Amazonas - AM",
    "BA": "Bahia - BA",
    "CE": "Ceará - CE",
    "DF": "Distrito Federal - DF",
    "ES": "Espírito Santo - ES",
    "GO": "Goiás - GO",
    "MA": "Maranhão - MA",
    "MT": "Mato Grosso - MT",
    "MS": "Mato Grosso do Sul - MS",
    "MG": "Minas Gerais - MG",
    "PA": "Pará - PA",
    "PB": "Paraíba - PB",
    "PR": "Paraná - PR",
    "PE": "Pernambuco - PE",
    "PI": "Piauí - PI",
    "RJ": "Rio de Janeiro - RJ",
    "RN": "Rio Grande do Norte - RN",
    "RS": "Rio Grande do Sul - RS",
    "RO": "Rondônia - RO",
    "RR": "Roraima - RR",
    "SC": "Santa Catarina - SC",
    "SP": "São Paulo - SP",
    "SE": "Sergipe - SE",
    "TO": "Tocantins - TO",
}

COLUNAS_SAIDA = [
    "data_execucao",
    "ncm_entrada",
    "uf_origem",
    "uf_destino",
    "ncm_resultado",
    "segmento_resultado",
    "cest",
    "descricao_resultado",
    "aliquota_interna",
    "fundo",
    "aliquota_efetiva",
    "mva_original",
    "mva_ajustada_4",
    "mva_ajustada_7",
    "mva_ajustada_12",
    "ipi_ncm",
    "ipi_descricao",
    "ipi_aliquota",
    "ipi_notas",
    "pis_cumulativo",
    "cofins_cumulativo",
    "pis_nao_cumulativo",
    "cofins_nao_cumulativo",
    "erro_icms",
    "erro_ipi",
    "erro_pis_cofins",
    "status",
]


@dataclass
class ResultadoLinha:
    data_execucao: str
    ncm_entrada: str
    uf_origem: str
    uf_destino: str
    status: str
    ncm_resultado: str = ""
    cest: str = ""
    segmento_resultado: str = ""
    descricao_resultado: str = ""
    uf_detalhe: str = ""
    ncm_detalhe: str = ""
    descricao_detalhe: str = ""
    aliquota_interna: str = ""
    fundo: str = ""
    aliquota_efetiva: str = ""
    mva_original: str = ""
    mva_ajustada_4: str = ""
    mva_ajustada_7: str = ""
    mva_ajustada_12: str = ""
    ipi_ncm: str = ""
    ipi_descricao: str = ""
    ipi_aliquota: str = ""
    ipi_notas: str = ""
    pis_cumulativo: str = ""
    cofins_cumulativo: str = ""
    pis_nao_cumulativo: str = ""
    cofins_nao_cumulativo: str = ""
    erro_icms: str = ""
    erro_ipi: str = ""
    erro_pis_cofins: str = ""


def normalizar_texto(txt: Any) -> str:
    import unicodedata
    if txt is None:
        return ""
    s = str(txt)
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = s.lower()
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def limpar_ncm(valor: Any) -> str:
    if valor is None:
        return ""
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    s = str(valor).strip()
    # Remove .0 de números vindos do Excel
    s = re.sub(r"\.0$", "", s)
    dig = re.sub(r"\D", "", s)
    return dig


def ler_ncms(path_excel: Path) -> list[str]:
    wb = load_workbook(path_excel, data_only=True)
    ws = wb["NCM"] if "NCM" in wb.sheetnames else wb[wb.sheetnames[0]]

    header_row = None
    col_ncm = None
    for r in range(1, min(ws.max_row, 20) + 1):
        for c in range(1, ws.max_column + 1):
            val = ws.cell(r, c).value
            if val is not None and normalizar_texto(val) == "ncm":
                header_row = r
                col_ncm = c
                break
        if col_ncm:
            break

    if not col_ncm:
        # fallback: primeira coluna
        header_row = 1
        col_ncm = 1

    ncms: list[str] = []
    vistos = set()
    for r in range(header_row + 1, ws.max_row + 1):
        ncm = limpar_ncm(ws.cell(r, col_ncm).value)
        if ncm and ncm not in vistos:
            ncms.append(ncm)
            vistos.add(ncm)
    return ncms


class SaidaExcel:
    def __init__(self, path: Path, retomar: bool = False):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._feitas: set[tuple[str, str, str, str, str]] = set()
        self._linhas_por_chave: dict[tuple[str, str, str, str, str], int] = {}

        if retomar and path.exists():
            self.wb = load_workbook(path)
            self.ws = self.wb.active
            self._garantir_cabecalho_atualizado()
            self._carregar_feitas()
        else:
            self.wb = Workbook()
            self.ws = self.wb.active
            self.ws.title = "Resultado"
            self.ws.append(COLUNAS_SAIDA)
            self.salvar()

    def _garantir_cabecalho_atualizado(self):
        """Reorganiza workbook antigo para o cabeçalho da versão atual.

        Útil quando o usuário usa --retomar em uma saída criada por V8/V9.
        Preserva os dados das colunas que continuam existindo e remove as
        colunas redundantes da versão anterior.
        """
        headers_atuais = [self.ws.cell(1, c).value for c in range(1, self.ws.max_column + 1)]
        if headers_atuais == COLUNAS_SAIDA:
            return

        idx_antigo = {h: i + 1 for i, h in enumerate(headers_atuais) if h}
        aliases = {
            "uf_destino": "uf_pesquisada",
            "segmento_resultado": "segmento_alvo",
            "erro_icms": "erro",
        }
        linhas_reorganizadas = []
        for row in range(2, self.ws.max_row + 1):
            nova_linha = []
            for col in COLUNAS_SAIDA:
                old_idx = idx_antigo.get(col) or idx_antigo.get(aliases.get(col, ""))
                valor = self.ws.cell(row, old_idx).value if old_idx else ""
                if col == "uf_origem" and not valor:
                    valor = UF_ORIGEM
                nova_linha.append(valor)
            # Evita migrar linhas totalmente vazias.
            if any(v not in (None, "") for v in nova_linha):
                linhas_reorganizadas.append(nova_linha)

        self.ws.delete_rows(1, self.ws.max_row)
        self.ws.append(COLUNAS_SAIDA)
        for linha in linhas_reorganizadas:
            self.ws.append(linha)
        self.salvar()

    def _carregar_feitas(self):
        headers = [self.ws.cell(1, c).value for c in range(1, self.ws.max_column + 1)]
        idx = {h: i + 1 for i, h in enumerate(headers) if h}
        for row in range(2, self.ws.max_row + 1):
            ncm = str(self.ws.cell(row, idx.get("ncm_entrada", 0)).value or "")
            uf = str(self.ws.cell(row, idx.get("uf_destino", 0)).value or "")
            cest = str(self.ws.cell(row, idx.get("cest", 0)).value or "")
            seg = str(self.ws.cell(row, idx.get("segmento_resultado", 0)).value or "")
            desc = str(self.ws.cell(row, idx.get("descricao_resultado", 0)).value or "")
            campos_federais = (
                "ipi_aliquota", "pis_cumulativo", "cofins_cumulativo",
                "pis_nao_cumulativo", "cofins_nao_cumulativo",
                "erro_ipi", "erro_pis_cofins",
            )
            tem_coleta_nova = any(
                self.ws.cell(row, idx[campo]).value not in (None, "")
                for campo in campos_federais
                if campo in idx
            )
            if ncm and uf:
                self._linhas_por_chave[self._chave(ncm, uf, cest, seg, desc)] = row
            if ncm and uf and tem_coleta_nova:
                self._feitas.add(self._chave(ncm, uf, cest, seg, desc))

    @staticmethod
    def _chave(ncm: str, uf: str, cest: str, segmento: str, descricao: str):
        return (
            limpar_ncm(ncm),
            uf.strip().upper(),
            normalizar_texto(cest),
            normalizar_texto(segmento),
            normalizar_texto(descricao),
        )

    def ja_feito(self, ncm: str, uf: str, linha: Optional[dict[str, str]] = None) -> bool:
        linha = linha or {}
        return self._chave(
            ncm,
            uf,
            linha.get("cest", ""),
            linha.get("segmento_resultado", ""),
            linha.get("descricao_resultado", ""),
        ) in self._feitas

    def append(self, r: ResultadoLinha):
        data = asdict(r)
        chave = self._chave(
            r.ncm_entrada,
            r.uf_destino,
            r.cest,
            r.segmento_resultado,
            r.descricao_resultado,
        )
        valores = [data.get(col, "") for col in COLUNAS_SAIDA]
        linha_existente = self._linhas_por_chave.get(chave)
        if linha_existente:
            for coluna, valor in enumerate(valores, start=1):
                self.ws.cell(linha_existente, coluna).value = valor
        else:
            self.ws.append(valores)
            self._linhas_por_chave[chave] = self.ws.max_row
        self._feitas.add(chave)
        self.salvar()

    def salvar(self):
        self.wb.save(self.path)


def log(msg: str):
    print(msg, flush=True)


def obter_pagina_ativa(context):
    paginas = [p for p in context.pages if not p.is_closed()]
    if not paginas:
        raise RuntimeError("Nenhuma aba do Chrome encontrada no CDP.")
    return paginas[-1]


def esconder_flutuantes(ctx):
    """Esconde chat/mascote/elementos fixos que podem interceptar clique."""
    try:
        ctx.evaluate(
            r"""
            () => {
              const css = `
                .lottie-animation-container,
                [class*="chat" i],
                [class*="whatsapp" i],
                [class*="assist" i],
                [class*="mascot" i],
                [class*="avatar" i] {
                  pointer-events: none !important;
                }
              `;
              let st = document.getElementById('robo-econet-css');
              if (!st) {
                st = document.createElement('style');
                st.id = 'robo-econet-css';
                document.documentElement.appendChild(st);
              }
              st.textContent = css;
            }
            """
        )
    except Exception:
        pass


def fechar_modais_bloqueadores(ctx):
    """Fecha avisos do site que ficam sobre a ferramenta e interceptam cliques."""
    try:
        ctx.evaluate(
            r"""
            () => {
              const limpa = s => (s || '').replace(/\s+/g, ' ').trim();
              const dialogs = Array.from(document.querySelectorAll(
                '.v-dialog, [role="dialog"], .v-overlay--active .v-overlay__content'
              ));
              for (const dialog of dialogs) {
                const texto = limpa(dialog.innerText || '');
                if (!/Termos e Condi[cç][oõ]es|termos de uso/i.test(texto)) continue;
                const botao = dialog.querySelector(
                  'button[aria-label*="close" i], button[aria-label*="fechar" i], '
                  + '.mdi-window-close, .mdi-close, button'
                );
                if (!botao) continue;
                botao.dispatchEvent(new MouseEvent('click', {bubbles:true, cancelable:true, view:window}));
                try { botao.click(); } catch(e) {}
              }
            }
            """
        )
        time.sleep(0.25)
    except Exception:
        pass


def recarregar_contexto(ctx, motivo: str = ""):
    """Equivalente ao F5, inclusive quando o contexto é um frame."""
    if motivo:
        log(f"    [RETRY] {motivo} Recarregando a página...")
    try:
        ctx.reload(wait_until="domcontentloaded", timeout=60000)
    except Exception:
        try:
            ctx.goto(APP_URL, wait_until="domcontentloaded", timeout=60000)
        except Exception:
            ctx.evaluate("() => window.location.reload()")
    time.sleep(1.0)


def aguardar_lista_pronta(ctx, timeout: int = 35000):
    """Só libera quando a tela inicial realmente terminou de carregar."""
    ctx.wait_for_selector(".barra-pesquisa-st", timeout=timeout)
    ctx.wait_for_function(
        """
        () => {
          const txt = document.body ? (document.body.innerText || '') : '';
          return txt.includes('Mercadorias Sujeitas') && txt.includes('Pesquisar por');
        }
        """,
        timeout=timeout,
    )
    esconder_flutuantes(ctx)
    fechar_modais_bloqueadores(ctx)


def abrir_lista_st(page, preferir_direto: bool = True):
    """
    Retorna Page ou Frame que contém a tela lista-st.
    Preferência: abrir app/lista-st diretamente na aba atual para evitar busca geral/topo.
    Fallback: usar iframe alvo já carregado no site principal.
    """
    if preferir_direto:
        ultimo_erro = None
        for tentativa in range(1, 4):
            try:
                log(f"[TELA] Abrindo direto: {APP_URL} (tentativa {tentativa}/3)")
                page.goto(APP_URL, wait_until="domcontentloaded", timeout=60000)
                aguardar_lista_pronta(page)
                return page
            except Exception as e:
                ultimo_erro = e
                if tentativa < 3:
                    recarregar_contexto(page, "Lista ST não ficou pronta.")
        log(f"[TELA] Direto falhou, tentando iframe existente. Detalhe: {ultimo_erro}")

    # Fallback: iframe alvo
    for fr in page.frames:
        if "app/lista-st" in (fr.url or "") or fr.name == "alvo":
            try:
                fr.wait_for_selector(".barra-pesquisa-st", timeout=30000)
                esconder_flutuantes(fr)
                log("[TELA] Usando iframe/frame alvo já carregado.")
                return fr
            except Exception:
                pass

    # Fallback: se estiver no site novo, injeta src no iframe alvo
    try:
        log("[TELA] Tentando carregar lista-st dentro do iframe alvo...")
        page.evaluate(
            f"""
            () => {{
              const iframe = document.querySelector('iframe[name="alvo"], iframe#alvo');
              if (!iframe) throw new Error('iframe alvo não encontrado');
              iframe.src = '{APP_URL}';
            }}
            """
        )
        deadline = time.time() + 60
        while time.time() < deadline:
            for fr in page.frames:
                if "app/lista-st" in (fr.url or ""):
                    fr.wait_for_selector(".barra-pesquisa-st", timeout=30000)
                    esconder_flutuantes(fr)
                    return fr
            time.sleep(0.5)
    except Exception as e:
        raise RuntimeError(f"Não consegui abrir a tela lista-st. {e}") from e

    raise RuntimeError("Não encontrei a tela/iframe app/lista-st com a barra de pesquisa.")


def scroll_top(ctx):
    try:
        ctx.evaluate("() => { (document.scrollingElement || document.documentElement).scrollTo(0, 0); }")
    except Exception:
        pass


def _texto_pagina(ctx) -> str:
    try:
        return ctx.evaluate("() => document.body ? (document.body.innerText || '') : ''") or ""
    except Exception:
        return ""


def resetar_para_pesquisa(ctx):
    """Volta à pesquisa e usa F5 automaticamente se o carregamento travar."""
    fechar_modais_bloqueadores(ctx)
    txt = _texto_pagina(ctx)
    if "Mercadorias Sujeitas" in txt and "Pesquisar por" in txt:
        scroll_top(ctx)
        return

    ultimo_erro = None
    for tentativa in range(1, 4):
        try:
            log(f"    [RESET] Voltando para a tela inicial (tentativa {tentativa}/3)...")
            ctx.goto(APP_URL, wait_until="domcontentloaded", timeout=60000)
            aguardar_lista_pronta(ctx)
            scroll_top(ctx)
            return
        except Exception as e:
            ultimo_erro = e
            if tentativa < 3:
                recarregar_contexto(ctx, "A Lista ST ficou carregando além do esperado.")
    raise RuntimeError(f"Lista ST não ficou pronta após 3 tentativas: {ultimo_erro}")


def esperar_tela_pesquisa(ctx):
    resetar_para_pesquisa(ctx)


def get_input_id_por_label(ctx, texto_label: str) -> str:
    label = ctx.locator(f"label:has-text('{texto_label}')").first
    label.wait_for(state="attached", timeout=20000)
    input_id = label.get_attribute("for")
    if not input_id:
        raise RuntimeError(f"Não achei o atributo 'for' do label {texto_label!r}.")
    return input_id


def limpar_campo_se_houver(ctx, aria_label: str):
    loc = ctx.locator(f".barra-pesquisa-st i[aria-label='{aria_label}']")
    try:
        if loc.count() > 0:
            loc.first.click(timeout=1500, force=True)
            time.sleep(0.2)
    except Exception:
        pass


def _texto_campo_estado(ctx) -> str:
    try:
        return ctx.locator(".barra-pesquisa-st .estados-custom").first.inner_text(timeout=5000)
    except Exception:
        try:
            return ctx.evaluate("""
                () => {
                  const el = document.querySelector('.barra-pesquisa-st .estados-custom');
                  return el ? (el.innerText || el.textContent || '') : '';
                }
            """)
        except Exception:
            return ""


def _estado_esta_selecionado(ctx, uf: str) -> bool:
    txt = normalizar_texto(_texto_campo_estado(ctx)).upper()
    if "NAO SAO VALIDAS" in txt:
        return False
    # Após selecionar, o chip costuma aparecer como "São Paulo - SP".
    # Não basta procurar só "SP" em qualquer lugar da página; por isso olhamos apenas o campo de UF.
    return (f"- {uf.upper()}" in txt) or txt.strip().endswith(f" {uf.upper()}") or txt.strip() == uf.upper()


def limpar_estados(ctx) -> bool:
    """Remove todos os chips de UF, inclusive valores inválidos acumulados."""
    fechar_modais_bloqueadores(ctx)
    for _ in range(8):
        texto = normalizar_texto(_texto_campo_estado(ctx)).strip()
        if not texto or texto.lower() == "selecione estados":
            return True
        limpar_campo_se_houver(ctx, "Clear Selecione Estados")
        try:
            ctx.evaluate(
                """
                () => {
                  const campo = document.querySelector('.barra-pesquisa-st .estados-custom');
                  if (!campo) return;
                  const fechar = campo.querySelector(
                    '.v-chip__close, button[aria-label*="close" i], button[aria-label*="remover" i]'
                  );
                  if (fechar) fechar.click();
                  const input = campo.querySelector('input');
                  if (input) {
                    input.value = '';
                    input.dispatchEvent(new Event('input', {bubbles:true}));
                  }
                }
                """
            )
        except Exception:
            pass
        time.sleep(0.2)
    texto = normalizar_texto(_texto_campo_estado(ctx)).strip()
    return not texto or texto.lower() == "selecione estados"


def _limpar_input_locator(locator):
    try:
        locator.fill("", timeout=2000)
        return
    except Exception:
        pass
    try:
        locator.press("Control+A", timeout=1000)
        locator.press("Backspace", timeout=1000)
    except Exception:
        pass


def _clicar_opcao_estado_visivel(ctx, uf: str, label: str) -> bool:
    alvo = normalizar_texto(label)
    sufixo1 = normalizar_texto(f"- {uf}")
    sufixo2 = normalizar_texto(f" {uf}")

    opcoes = ctx.locator(".v-overlay-container [role='option'], .v-overlay-container .v-list-item")
    try:
        total = min(opcoes.count(), 120)
    except Exception:
        total = 0

    for i in range(total):
        item = opcoes.nth(i)
        try:
            if not item.is_visible(timeout=300):
                continue
            texto = item.inner_text(timeout=500).strip()
        except Exception:
            continue

        ntexto = normalizar_texto(texto)
        # Exato: "São Paulo - SP". Também aceita qualquer opção que termine em "- SP".
        if ntexto == alvo or ntexto.endswith(sufixo1) or ntexto.endswith(sufixo2):
            try:
                item.scroll_into_view_if_needed(timeout=1000)
            except Exception:
                pass
            try:
                item.click(timeout=3000, force=True)
                return True
            except Exception:
                # Último fallback: clique no centro visual do item usando mouse real.
                try:
                    box = item.bounding_box(timeout=1000)
                    if box:
                        item.page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
                        return True
                except Exception:
                    pass
    return False


def _scroll_overlay_estados(ctx, pixels: int = 260):
    try:
        ctx.evaluate(
            """
            (pixels) => {
              const els = Array.from(document.querySelectorAll(
                '.v-overlay--active .v-overlay__content, .v-overlay--active .v-list, .v-overlay-container .v-overlay__content, .v-overlay-container .v-list'
              ));
              for (const el of els) {
                try { el.scrollTop = (el.scrollTop || 0) + pixels; } catch(e) {}
              }
            }
            """,
            pixels,
        )
    except Exception:
        pass


def _abrir_dropdown_estados(ctx, state_input):
    # Clica no input e também no campo pai, porque em Vuetify às vezes o clique útil é no .v-field.
    try:
        state_input.scroll_into_view_if_needed(timeout=5000)
    except Exception:
        pass
    try:
        state_input.click(timeout=5000, force=True)
        time.sleep(0.25)
        return
    except Exception:
        pass
    try:
        ctx.locator(".barra-pesquisa-st .estados-custom .v-field").first.click(timeout=5000, force=True)
        time.sleep(0.25)
    except Exception:
        pass


def selecionar_uf(page, ctx, uf: str, tentativa: int = 0):
    scroll_top(ctx)
    esperar_tela_pesquisa(ctx)

    uf = uf.strip().upper()
    label = ESTADOS_POR_UF.get(uf, uf)
    label_sem_acento = normalizar_texto(label)

    # Um clique só não basta quando o site criou vários chips ou aceitou
    # uma sigla como texto inválido. Remove tudo antes da nova seleção.
    if not limpar_estados(ctx):
        if tentativa == 0:
            log("    [UF] Campo inconsistente; recarregando a ferramenta...")
            ctx.goto(APP_URL, wait_until="domcontentloaded", timeout=60000)
            ctx.wait_for_selector(".barra-pesquisa-st", timeout=60000)
            fechar_modais_bloqueadores(ctx)
            return selecionar_uf(page, ctx, uf, tentativa=1)
        raise RuntimeError(f"Não consegui limpar as UFs anteriores. Campo: {_texto_campo_estado(ctx)!r}")

    state_input_id = get_input_id_por_label(ctx, "Selecione Estados")
    state_input = ctx.locator(f"#{state_input_id}").first

    def tentar_com_texto(texto_digitado: str) -> bool:
        _abrir_dropdown_estados(ctx, state_input)
        _limpar_input_locator(state_input)
        try:
            # Usar fill dispara evento de input. Em seguida usamos clique REAL no item do overlay.
            state_input.fill(texto_digitado, timeout=5000)
        except Exception:
            try:
                state_input.press("Control+A", timeout=1000)
                state_input.press("Backspace", timeout=1000)
                state_input.type(texto_digitado, delay=25, timeout=5000)
            except Exception:
                pass
        time.sleep(0.55)

        # Tenta clicar no item visível. Se a lista for virtualizada, vai rolando até encontrar.
        for _ in range(18):
            if _clicar_opcao_estado_visivel(ctx, uf, label):
                time.sleep(0.45)
                try:
                    page.keyboard.press("Escape")
                except Exception:
                    pass
                return _estado_esta_selecionado(ctx, uf)
            _scroll_overlay_estados(ctx, 260)
            time.sleep(0.18)

        return False

    # 1) Tentativa rápida: a sigla foi o método que funcionou de forma efetiva no site.
    # O clique continua seguro porque a opção é validada pelo final exato "- UF"
    # dentro do dropdown, evitando confundir SP com ES, por exemplo.
    if tentar_com_texto(uf):
        return

    # 2) Fallback pelo nome completo.
    if tentar_com_texto(label):
        return

    # 3) Fallback sem acento, caso o filtro do site normalize texto.
    if tentar_com_texto(label_sem_acento):
        return

    # Não usa Enter como último recurso: o componente aceita texto livre e o
    # transforma em chip inválido. Recarrega e tenta novamente uma única vez.
    if tentativa == 0:
        log(f"    [UF] Não confirmou {uf}; recarregando e tentando novamente...")
        ctx.goto(APP_URL, wait_until="domcontentloaded", timeout=60000)
        ctx.wait_for_selector(".barra-pesquisa-st", timeout=60000)
        fechar_modais_bloqueadores(ctx)
        return selecionar_uf(page, ctx, uf, tentativa=1)

    txt = _texto_campo_estado(ctx)
    raise RuntimeError(
        f"Não consegui confirmar seleção da UF {uf}. "
        f"Esperado algo como {label!r}. Texto do campo: {txt!r}"
    )

def garantir_tipo_ncm(page, ctx):
    """Garante que o segundo seletor da barra esteja em NCM."""
    try:
        barra_texto = ctx.locator(".barra-pesquisa-st").first.inner_text(timeout=5000)
        if "NCM" in barra_texto:
            return
    except Exception:
        pass

    # fallback por teclado no segundo combobox
    combos = ctx.locator(".barra-pesquisa-st input[role='combobox']")
    if combos.count() >= 2:
        combos.nth(1).click(timeout=5000, force=True)
        try:
            combos.nth(1).fill("NCM", timeout=3000)
        except Exception:
            page.keyboard.type("NCM")
        page.keyboard.press("Enter")
        time.sleep(0.4)


def preencher_ncm(ctx, ncm: str):
    scroll_top(ctx)
    limpar_campo_se_houver(ctx, "Clear Pesquisar por código NCM")
    input_id = get_input_id_por_label(ctx, "Pesquisar por código NCM")
    ncm_input = ctx.locator(f"#{input_id}").first
    ncm_input.scroll_into_view_if_needed(timeout=10000)
    ncm_input.click(timeout=10000, force=True)
    ncm_input.fill(ncm, timeout=10000)
    time.sleep(0.3)


def clicar_lupa(ctx):
    fechar_modais_bloqueadores(ctx)
    botao = ctx.locator(".barra-pesquisa-st button.bg-azul-lagoa-4").first
    botao.scroll_into_view_if_needed(timeout=10000)
    botao.click(timeout=10000, force=True)


def _executar_pesquisa_uma_vez(page, ctx, uf: str, ncm: str) -> list[dict[str, str]]:
    # Garante que não estamos presos no detalhe de um segmento anterior.
    resetar_para_pesquisa(ctx)

    log(f"    [UF] Selecionando {uf}...")
    selecionar_uf(page, ctx, uf)
    garantir_tipo_ncm(page, ctx)
    log(f"    [NCM] Preenchendo {ncm}...")
    preencher_ncm(ctx, ncm)
    log("    [BUSCA] Clicando na lupa da tela ICMS-ST...")
    clicar_lupa(ctx)

    # Aguarda o Vue atualizar. O site não navega, apenas troca componentes.
    ctx.wait_for_function(
        """
        () => {
          const normaliza = s => (s || '').normalize('NFD')
            .replace(/[\u0300-\u036f]/g, '').toLowerCase();
          const txt = normaliza(document.body ? (document.body.innerText || '') : '');
          return document.querySelectorAll('table tbody tr td').length > 0
              || txt.includes('0 resultados')
              || txt.includes('nenhum resultado')
              || txt.includes('nao foram encontrados');
        }
        """,
        timeout=35000,
    )
    time.sleep(0.8)
    linhas = extrair_todas_linhas_resultado(ctx)
    return linhas


def executar_pesquisa(page, ctx, uf: str, ncm: str) -> list[dict[str, str]]:
    """Repete a pesquisa após F5 quando a tela ou o resultado não terminam de carregar."""
    ultimo_erro = None
    for tentativa in range(1, 4):
        try:
            return _executar_pesquisa_uma_vez(page, ctx, uf, ncm)
        except Exception as e:
            ultimo_erro = e
            if tentativa < 3:
                recarregar_contexto(
                    ctx,
                    f"Pesquisa de {uf}/{ncm} falhou ou ficou carregando "
                    f"(tentativa {tentativa}/3).",
                )
    raise RuntimeError(f"Pesquisa de {uf}/{ncm} falhou após 3 tentativas: {ultimo_erro}")


def extrair_linhas_resultado(ctx) -> list[dict[str, str]]:
    """Extrai linhas da tabela de resultado.

    V7: não depende somente da classe v-data-table__tr--clickable, porque em
    algumas renderizações do Vuetify a linha aparece apenas como tr comum.
    """
    linhas = ctx.evaluate(
        """
        () => {
          const limpa = s => (s || '').replace(/\\s+/g, ' ').trim();
          const linhas = [];
          const trs = Array.from(document.querySelectorAll('table tbody tr, tr.v-data-table__tr, tr'));

          for (const tr of trs) {
            const tds = Array.from(tr.querySelectorAll('td')).map(td => limpa(td.innerText));
            if (tds.length < 4) continue;

            // A tabela de resultado tem: NCM | CEST | Segmento | Descrição | seta.
            // Evita capturar tabelas de detalhe como a de MVA.
            const primeiro = tds[0] || '';
            const segundo = tds[1] || '';
            const terceiro = tds[2] || '';
            if (!/^[0-9]{4}(\\.[0-9]{2})?(\\.[0-9]{2})?$/.test(primeiro)) continue;
            if (!segundo || !terceiro) continue;

            linhas.push({
              idx: linhas.length,
              ncm_resultado: primeiro,
              cest: segundo,
              segmento_resultado: terceiro,
              descricao_resultado: tds[3] || ''
            });
          }
          return linhas;
        }
        """
    )
    return linhas or []


def _clicar_proxima_pagina_resultados(ctx) -> bool:
    """Avança a paginação da tabela, quando houver outra página habilitada."""
    return bool(ctx.evaluate(
        """
        () => {
          const candidatos = Array.from(document.querySelectorAll('button'));
          const botao = candidatos.find(b => {
            const aria = (b.getAttribute('aria-label') || '').toLowerCase();
            const title = (b.getAttribute('title') || '').toLowerCase();
            return aria.includes('next page') || aria.includes('próxima página')
              || title.includes('next page') || title.includes('próxima página');
          });
          if (!botao || botao.disabled || botao.getAttribute('aria-disabled') === 'true') return false;
          botao.click();
          return true;
        }
        """
    ))


def _clicar_pagina_anterior_resultados(ctx) -> bool:
    return bool(ctx.evaluate(
        """
        () => {
          const candidatos = Array.from(document.querySelectorAll('button'));
          const botao = candidatos.find(b => {
            const aria = (b.getAttribute('aria-label') || '').toLowerCase();
            const title = (b.getAttribute('title') || '').toLowerCase();
            return aria.includes('previous page') || aria.includes('página anterior')
              || title.includes('previous page') || title.includes('página anterior');
          });
          if (!botao || botao.disabled || botao.getAttribute('aria-disabled') === 'true') return false;
          botao.click();
          return true;
        }
        """
    ))


def extrair_todas_linhas_resultado(ctx) -> list[dict[str, str]]:
    """Lê todos os segmentos, inclusive quando o resultado tem mais de uma página."""
    todas: list[dict[str, str]] = []
    chaves = set()

    for _ in range(100):
        atuais = extrair_linhas_resultado(ctx)
        for linha in atuais:
            chave = (
                normalizar_texto(linha.get("ncm_resultado", "")),
                normalizar_texto(linha.get("cest", "")),
                normalizar_texto(linha.get("segmento_resultado", "")),
                normalizar_texto(linha.get("descricao_resultado", "")),
            )
            if chave not in chaves:
                linha["idx_global"] = str(len(todas))
                todas.append(linha)
                chaves.add(chave)

        if not _clicar_proxima_pagina_resultados(ctx):
            break
        time.sleep(0.8)

    # Deixa a tabela novamente na primeira página para a abertura das linhas.
    for _ in range(100):
        if not _clicar_pagina_anterior_resultados(ctx):
            break
        time.sleep(0.4)

    return todas


def _linha_resultado_bate(atual: dict[str, str], alvo: dict[str, str]) -> bool:
    return all(
        normalizar_texto(atual.get(campo, "")) == normalizar_texto(alvo.get(campo, ""))
        for campo in ("ncm_resultado", "cest", "segmento_resultado", "descricao_resultado")
    )


def clicar_linha_resultado(ctx, linha_alvo: dict[str, str]) -> bool:
    """Abre a linha exata do resultado, sem depender de uma lista fixa de segmentos."""
    fechar_modais_bloqueadores(ctx)
    for _ in range(100):
        atuais = extrair_linhas_resultado(ctx)
        for posicao, atual in enumerate(atuais):
            if not _linha_resultado_bate(atual, linha_alvo):
                continue

            rows = ctx.locator("table tbody tr, tr.v-data-table__tr")
            candidatas = []
            for i in range(rows.count()):
                row = rows.nth(i)
                try:
                    cells = [
                        row.locator("td").nth(j).inner_text(timeout=1000).strip()
                        for j in range(min(row.locator("td").count(), 4))
                    ]
                except Exception:
                    continue
                if len(cells) < 4:
                    continue
                candidata = {
                    "ncm_resultado": cells[0],
                    "cest": cells[1],
                    "segmento_resultado": cells[2],
                    "descricao_resultado": cells[3],
                }
                if not _linha_resultado_bate(candidata, linha_alvo):
                    continue

                for loc in [row.locator("td").last, row]:
                    try:
                        loc.scroll_into_view_if_needed(timeout=3000)
                        loc.click(timeout=4000, force=True)
                        if _esperar_abertura_detalhe_curta(ctx, 7000):
                            return True
                    except Exception:
                        pass
                # Fallback para linhas em que o clique forçado do Playwright não
                # dispara o evento usado pelo componente Vue.
                try:
                    clicou = ctx.evaluate(
                        r"""
                        (alvo) => {
                          const norm = s => (s || '').normalize('NFD')
                            .replace(/[\u0300-\u036f]/g, '').toLowerCase()
                            .replace(/\s+/g, ' ').trim();
                          const esperado = [alvo.ncm_resultado, alvo.cest,
                            alvo.segmento_resultado, alvo.descricao_resultado].map(norm);
                          for (const tr of document.querySelectorAll('table tbody tr')) {
                            const atual = Array.from(tr.querySelectorAll('td')).slice(0, 4)
                              .map(td => norm(td.innerText));
                            if (atual.length < 4 || !atual.every((v, i) => v === esperado[i])) continue;
                            tr.scrollIntoView({block:'center', inline:'nearest'});
                            const destino = tr.lastElementChild || tr;
                            for (const tipo of ['pointerdown','mousedown','pointerup','mouseup','click']) {
                              destino.dispatchEvent(new MouseEvent(tipo, {
                                bubbles:true, cancelable:true, view:window
                              }));
                            }
                            try { destino.click(); } catch(e) {}
                            return true;
                          }
                          return false;
                        }
                        """,
                        linha_alvo,
                    )
                    if clicou and _esperar_abertura_detalhe_curta(ctx, 7000):
                        return True
                except Exception:
                    pass
            return False

        if not _clicar_proxima_pagina_resultados(ctx):
            return False
        time.sleep(0.8)
    return False


def encontrar_linha_segmento(linhas: list[dict[str, str]], segmento_alvo: str) -> Optional[dict[str, str]]:
    alvo = normalizar_texto(segmento_alvo).replace("'", '"')
    for linha in linhas:
        seg = normalizar_texto(linha.get("segmento_resultado", "")).replace("'", '"')
        if alvo == seg or alvo in seg or seg in alvo:
            return linha
    return None


def _segmento_bate(texto: str, segmento_alvo: str) -> bool:
    t = normalizar_texto(texto).replace("'", '"')
    alvo = normalizar_texto(segmento_alvo).replace("'", '"')
    if t == alvo or alvo in t or t in alvo:
        return True
    if "materiais" in alvo and "eletric" in alvo:
        return "materiais" in t and "eletric" in t
    if "lampadas" in alvo or "reatores" in alvo or "starter" in alvo:
        return "lampadas" in t and "reatores" in t and "starter" in t
    return False


def _ja_abriu_detalhe(ctx) -> bool:
    try:
        return bool(ctx.evaluate(
            """
            () => {
              const txt = document.body ? (document.body.innerText || '') : '';
              return txt.includes('Alíquota Interna')
                  && txt.includes('Alíquota Efetiva')
                  && !txt.includes('Resultado para busca');
            }
            """
        ))
    except Exception:
        return False


def _esperar_abertura_detalhe_curta(ctx, timeout_ms: int = 7000) -> bool:
    try:
        ctx.wait_for_function(
            """
            () => {
              const txt = document.body ? (document.body.innerText || '') : '';
              return txt.includes('Alíquota Interna')
                  && txt.includes('Alíquota Efetiva')
                  && !txt.includes('Resultado para busca');
            }
            """,
            timeout=timeout_ms,
        )
        return True
    except Exception:
        return _ja_abriu_detalhe(ctx)


def _marcar_linha_segmento(ctx, segmento_alvo: str) -> bool:
    """Marca no DOM a linha do segmento alvo com data-robo-segmento='1'."""
    return bool(ctx.evaluate(
        """
        (segmentoAlvo) => {
          const norm = s => (s || '')
            .normalize('NFD').replace(/[\u0300-\u036f]/g, '')
            .replace(/[“”]/g, '"').replace(/[’]/g, "'")
            .toLowerCase().replace(/\\s+/g, ' ').trim();

          const alvo = norm(segmentoAlvo).replace(/'/g, '"');
          const bate = (texto) => {
            const t = norm(texto).replace(/'/g, '"');
            if (t === alvo || t.includes(alvo) || alvo.includes(t)) return true;
            if (alvo.includes('materiais') && alvo.includes('eletric')) {
              return t.includes('materiais') && t.includes('eletric');
            }
            if (alvo.includes('lampadas') || alvo.includes('reatores') || alvo.includes('starter')) {
              return t.includes('lampadas') && t.includes('reatores') && t.includes('starter');
            }
            return false;
          };

          document.querySelectorAll('[data-robo-segmento]').forEach(e => e.removeAttribute('data-robo-segmento'));

          const trs = Array.from(document.querySelectorAll('table tbody tr, tr.v-data-table__tr, tr'));
          for (const tr of trs) {
            const tds = Array.from(tr.querySelectorAll('td'));
            if (tds.length < 4) continue;
            const seg = tds[2]?.innerText || '';
            if (!bate(seg)) continue;
            tr.setAttribute('data-robo-segmento', '1');
            tr.scrollIntoView({block: 'center', inline: 'nearest'});
            return true;
          }
          return false;
        }
        """,
        segmento_alvo,
    ))


def _clicar_linha_marcada_por_dom(ctx) -> bool:
    return bool(ctx.evaluate(
        """
        () => {
          const tr = document.querySelector('tr[data-robo-segmento="1"]');
          if (!tr) return false;
          const alvo = tr.querySelector('.arrow, .mdi-arrow-right, td:last-child, td:nth-child(3)') || tr;
          alvo.scrollIntoView({block: 'center', inline: 'nearest'});

          const eventos = ['pointerover', 'mouseover', 'pointerdown', 'mousedown', 'pointerup', 'mouseup', 'click'];
          for (const nome of eventos) {
            try {
              alvo.dispatchEvent(new MouseEvent(nome, {bubbles: true, cancelable: true, view: window}));
            } catch(e) {}
            try {
              tr.dispatchEvent(new MouseEvent(nome, {bubbles: true, cancelable: true, view: window}));
            } catch(e) {}
          }
          try { alvo.click(); } catch(e) {}
          try { tr.click(); } catch(e) {}
          return true;
        }
        """
    ))


def clicar_segmento(ctx, segmento_alvo: str) -> bool:
    """Abre o detalhe do segmento alvo.

    V7 usa 3 camadas:
    1. localizar a linha pelo texto da coluna Segmento;
    2. clique por eventos DOM;
    3. clique por coordenada real do mouse no centro da linha e na última célula.
    """
    log(f"    [SEGMENTO] Procurando linha na tabela: {segmento_alvo}")

    try:
        ctx.wait_for_function(
            """
            () => {
              const txt = document.body ? (document.body.innerText || '') : '';
              return txt.includes('Resultado para busca') || document.querySelectorAll('table tbody tr').length > 0;
            }
            """,
            timeout=10000,
        )
    except Exception:
        pass

    if not _marcar_linha_segmento(ctx, segmento_alvo):
        return False

    try:
        if _clicar_linha_marcada_por_dom(ctx) and _esperar_abertura_detalhe_curta(ctx, 5000):
            return True
    except Exception:
        pass

    row = ctx.locator('tr[data-robo-segmento="1"]').first
    try:
        row.scroll_into_view_if_needed(timeout=5000)
    except Exception:
        pass
    time.sleep(0.25)

    candidatos = [
        row.locator('td').last,
        row.locator('td').nth(2),
        row,
    ]
    for loc in candidatos:
        try:
            loc.click(timeout=3500, force=True)
            if _esperar_abertura_detalhe_curta(ctx, 5000):
                return True
        except Exception:
            pass

    try:
        page = ctx.page
        for loc in [row.locator('td').last, row.locator('td').nth(2), row]:
            try:
                box = loc.bounding_box(timeout=2000)
            except Exception:
                box = None
            if not box:
                continue
            page.mouse.move(box['x'] + box['width'] / 2, box['y'] + box['height'] / 2)
            page.mouse.down()
            time.sleep(0.05)
            page.mouse.up()
            if _esperar_abertura_detalhe_curta(ctx, 5000):
                return True
    except Exception:
        pass

    try:
        row.focus(timeout=2000)
        ctx.page.keyboard.press('Enter')
        if _esperar_abertura_detalhe_curta(ctx, 5000):
            return True
    except Exception:
        pass

    return _ja_abriu_detalhe(ctx)


def clicar_segmento_antigo(ctx, segmento_alvo: str) -> bool:
    return bool(ctx.evaluate(
        """
        (segmentoAlvo) => {
          const norm = s => (s || '')
            .normalize('NFD').replace(/[\u0300-\u036f]/g, '')
            .replace(/[“”]/g, '"').replace(/[’]/g, "'")
            .toLowerCase().replace(/\\s+/g, ' ').trim();
          const alvo = norm(segmentoAlvo);
          const rows = Array.from(document.querySelectorAll('tr.v-data-table__tr--clickable'));
          for (const tr of rows) {
            const tds = Array.from(tr.querySelectorAll('td'));
            const seg = norm(tds[2]?.innerText || '');
            if (seg === alvo || seg.includes(alvo) || alvo.includes(seg)) {
              tr.scrollIntoView({block:'center'});
              tr.dispatchEvent(new MouseEvent('mouseover', {bubbles:true, cancelable:true, view:window}));
              tr.dispatchEvent(new MouseEvent('mousedown', {bubbles:true, cancelable:true, view:window}));
              tr.dispatchEvent(new MouseEvent('mouseup', {bubbles:true, cancelable:true, view:window}));
              tr.click();
              return true;
            }
          }
          return false;
        }
        """,
        segmento_alvo,
    ))


def esperar_detalhe(ctx):
    """Espera a tela de detalhe e abre a tabela MVA da linha correta.

    V8/V9: a tela tem duas setas visuais. A seta de cima pertence ao produto/segmento
    selecionado; a seta que precisamos fica na linha da tabela de alíquotas
    (UF | NCM | Descrição | Alíquota Interna | Fundo | Alíquota Efetiva).
    Por isso a função procura primeiro o cabeçalho da tabela de alíquotas e só
    depois clica no expansion panel imediatamente abaixo desse cabeçalho.
    """
    try:
        ctx.wait_for_function(
            """
            () => {
              const txt = document.body ? (document.body.innerText || '') : '';
              return txt.includes('Alíquota Interna') && txt.includes('Alíquota Efetiva');
            }
            """,
            timeout=30000,
        )
    except PlaywrightTimeoutError:
        pass
    time.sleep(0.5)

    abriu = False
    try:
        abriu = bool(ctx.evaluate(
            """
            () => {
              const limpa = s => (s || '').replace(/\\s+/g, ' ').trim();

              function acharHeaderAliquota() {
                const candidatos = Array.from(document.querySelectorAll('div'));
                return candidatos.find(d => {
                  const t = limpa(d.innerText || '');
                  if (!t.includes('Alíquota Interna') || !t.includes('Alíquota Efetiva')) return false;
                  if (!t.includes('UF') || !t.includes('NCM')) return false;
                  // O cabeçalho real é uma linha curta. Evita pegar containers enormes.
                  return t.length < 160;
                });
              }

              function acharPainelAliquota() {
                // Procura primeiro a linha interna de alíquotas. A tela também
                // possui um painel externo de produto/CEST; querySelector sem
                // esta validação acabava clicando na seta desse painel externo.
                const panelsDiretos = Array.from(document.querySelectorAll('.v-expansion-panel'));
                const painelDireto = panelsDiretos.find(p => {
                  const title = Array.from(p.children).find(e => e.classList?.contains('v-expansion-panel-title'));
                  const t = limpa(title?.innerText || '');
                  return (Boolean(title?.querySelector('.eco-w-90.d-flex.align-center')) && t.includes('%'))
                    || t.toLowerCase().includes('nao consta na relacao')
                    || t.toLowerCase().includes('não consta na relação');
                });
                if (painelDireto) return painelDireto;

                const header = acharHeaderAliquota();
                if (header) {
                  let el = header.nextElementSibling;
                  for (let i = 0; el && i < 8; i++, el = el.nextElementSibling) {
                    if (el.matches && el.matches('.v-expansion-panels')) {
                      const panel = el.querySelector('.v-expansion-panel');
                      if (panel) return panel;
                    }
                    const panel = el?.querySelector?.('.v-expansion-panel');
                    if (panel) return panel;
                  }
                  const pai = header.parentElement;
                  const panel = pai?.querySelector?.('.v-expansion-panels .v-expansion-panel');
                  if (panel) return panel;
                }

                // Fallback: pega um painel cujo título contenha as colunas de alíquota,
                // mas não pega o painel superior do produto.
                const panels = Array.from(document.querySelectorAll('.v-expansion-panel'));
                return panels.find(p => {
                  const title = p.querySelector('.v-expansion-panel-title');
                  const t = limpa(title?.innerText || '');
                  return /\b[A-Z]{2}\b/.test(t) && t.includes('%') && !t.includes('Resultado para busca');
                }) || null;
              }

              const panel = acharPainelAliquota();
              if (!panel) return false;

              document.querySelectorAll('[data-robo-painel-aliquota]').forEach(e => e.removeAttribute('data-robo-painel-aliquota'));
              panel.setAttribute('data-robo-painel-aliquota', '1');
              panel.scrollIntoView({block: 'center', inline: 'nearest'});

              const title = panel.querySelector('.v-expansion-panel-title');
              if (!title) return false;

              const textoPanel = limpa(panel.innerText || '');
              const jaTemMva = textoPanel.includes('Tipo de Cálculo') || /\bMVA\b/.test(textoPanel);
              const expandido = title.getAttribute('aria-expanded') === 'true';

              // Clica na linha certa. Mesmo se o título já estiver expandido, em alguns casos
              // o conteúdo MVA ainda não foi renderizado; por isso valida pelo texto.
              if (!expandido || !jaTemMva) {
                const icon = title.querySelector('.v-expansion-panel-title__icon, .mdi-chevron-down, .mdi-chevron-up');
                const alvo = icon || title;
                alvo.dispatchEvent(new MouseEvent('mouseover', {bubbles:true, cancelable:true, view:window}));
                alvo.dispatchEvent(new MouseEvent('mousedown', {bubbles:true, cancelable:true, view:window}));
                alvo.dispatchEvent(new MouseEvent('mouseup', {bubbles:true, cancelable:true, view:window}));
                alvo.dispatchEvent(new MouseEvent('click', {bubbles:true, cancelable:true, view:window}));
                try { alvo.click(); } catch(e) {}
              }
              return true;
            }
            """
        ))
    except Exception:
        abriu = False

    if abriu:
        try:
            ctx.wait_for_function(
                """
                () => {
                  const p = document.querySelector('[data-robo-painel-aliquota="1"]');
                  const txt = p ? (p.innerText || '') : (document.body?.innerText || '');
                  return txt.includes('Tipo de Cálculo') || /\bMVA\b/.test(txt);
                }
                """,
                timeout=12000,
            )
        except PlaywrightTimeoutError:
            pass
    time.sleep(0.8)


def extrair_detalhe(ctx) -> dict[str, str]:
    detalhe = ctx.evaluate(
        """
        () => {
          const limpa = s => (s || '').replace(/\\s+/g, ' ').trim();

          function acharHeaderAliquota() {
            const candidatos = Array.from(document.querySelectorAll('div'));
            return candidatos.find(d => {
              const t = limpa(d.innerText || '');
              return t.includes('UF')
                  && t.includes('NCM')
                  && t.includes('Alíquota Interna')
                  && t.includes('Alíquota Efetiva')
                  && t.length < 160;
            });
          }

          function acharPainelAliquota() {
            let panel = document.querySelector('[data-robo-painel-aliquota="1"]');
            if (panel) {
              const titleMarcado = Array.from(panel.children)
                .find(e => e.classList?.contains('v-expansion-panel-title'));
              const tMarcado = limpa(titleMarcado?.innerText || '');
              if ((Boolean(titleMarcado?.querySelector('.eco-w-90.d-flex.align-center')) && tMarcado.includes('%'))
                  || tMarcado.toLowerCase().includes('nao consta na relacao')
                  || tMarcado.toLowerCase().includes('não consta na relação')) return panel;
            }

            const panelsDiretos = Array.from(document.querySelectorAll('.v-expansion-panel'));
            panel = panelsDiretos.find(p => {
              const title = Array.from(p.children).find(e => e.classList?.contains('v-expansion-panel-title'));
              const t = limpa(title?.innerText || '');
              return (Boolean(title?.querySelector('.eco-w-90.d-flex.align-center')) && t.includes('%'))
                || t.toLowerCase().includes('nao consta na relacao')
                || t.toLowerCase().includes('não consta na relação');
            });
            if (panel) return panel;

            const header = acharHeaderAliquota();
            if (header) {
              let el = header.nextElementSibling;
              for (let i = 0; el && i < 8; i++, el = el.nextElementSibling) {
                if (el.matches && el.matches('.v-expansion-panels')) {
                  panel = el.querySelector('.v-expansion-panel');
                  if (panel) return panel;
                }
                panel = el?.querySelector?.('.v-expansion-panel');
                if (panel) return panel;
              }
              panel = header.parentElement?.querySelector?.('.v-expansion-panels .v-expansion-panel');
              if (panel) return panel;
            }

            const panels = Array.from(document.querySelectorAll('.v-expansion-panel'));
            return panels.find(p => {
              const title = p.querySelector('.v-expansion-panel-title');
              const t = limpa(title?.innerText || '');
              return /\b[A-Z]{2}\b/.test(t) && t.includes('%');
            }) || null;
          }

          const panel = acharPainelAliquota();
          if (!panel) return {erro: 'Painel de alíquotas não encontrado'};

          const title = panel.querySelector('.v-expansion-panel-title') || panel;
          const centros = Array.from(title.querySelectorAll('.eco-w-90.text-center')).map(e => limpa(e.innerText));
          const ufBox = title.querySelector('.eco-w-90.d-flex.align-center');
          const desc = title.querySelector('.linha-overflow');

          const out = {
            uf_detalhe: '',
            ncm_detalhe: '',
            descricao_detalhe: '',
            aliquota_interna: '',
            fundo: '',
            aliquota_efetiva: '',
            mva_original: '',
            mva_ajustada_4: '',
            mva_ajustada_7: '',
            mva_ajustada_12: '',
            erro: ''
          };

          // Layout principal do painel:
          // UF | NCM | Descrição | Alíquota Interna | Fundo | Alíquota Efetiva | seta
          out.uf_detalhe = limpa(ufBox?.innerText || '');
          out.ncm_detalhe = centros[0] || '';
          out.descricao_detalhe = limpa(desc?.innerText || title.getAttribute('title') || '');
          if (centros.length >= 4) {
            out.aliquota_interna = centros[centros.length - 3] || '';
            out.fundo = centros[centros.length - 2] || '';
            out.aliquota_efetiva = centros[centros.length - 1] || '';
          }

          // Fallback caso as classes mudem: tenta ler pelo texto do título.
          if (!out.aliquota_interna || !out.ncm_detalhe) {
            const t = limpa(title.innerText || '');
            const m = t.match(/\\b([A-Z]{2})\\b\\s+([0-9.]+)\\s+(.+?)\\s+([0-9]+(?:[,.][0-9]+)?%|-)\\s+([0-9]+(?:[,.][0-9]+)?%|-)\\s+([0-9]+(?:[,.][0-9]+)?%|-)(?:\\s|$)/);
            if (m) {
              out.uf_detalhe = out.uf_detalhe || m[1];
              out.ncm_detalhe = out.ncm_detalhe || m[2];
              out.descricao_detalhe = out.descricao_detalhe || m[3];
              out.aliquota_interna = out.aliquota_interna || m[4];
              out.fundo = out.fundo || m[5];
              out.aliquota_efetiva = out.aliquota_efetiva || m[6];
            }
          }

          const textoSemAcento = limpa(panel.innerText || '')
            .normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
          if (textoSemAcento.includes('nao consta na relacao de mercadorias sujeitas')) {
            out.erro = 'A própria Econet informa que a mercadoria não está sujeita à ST nesta UF';
            return out;
          }

          // Garante que a tabela MVA esteja aberta. Clica no title do painel correto, nunca no painel superior.
          const panelTextAntes = limpa(panel.innerText || '');
          if (!panelTextAntes.includes('Tipo de Cálculo') && !/\bMVA\b/.test(panelTextAntes)) {
            const titleBtn = panel.querySelector('.v-expansion-panel-title');
            if (titleBtn) {
              const icon = titleBtn.querySelector('.v-expansion-panel-title__icon, .mdi-chevron-down, .mdi-chevron-up');
              try { (icon || titleBtn).click(); } catch(e) {}
            }
          }

          function normCabecalho(s) {
            return limpa(s)
              .normalize('NFD').replace(/[\u0300-\u036f]/g, '')
              .toLowerCase()
              .replace(/\\s+/g, ' ')
              .trim();
          }

          function preencherMvaPorCabecalho(cabecalhos, valoresLinha, textoTabela) {
            // A linha MVA e o cabeçalho têm o mesmo índice:
            // Tipo de Cálculo | Original | Ajustada 4% | Ajustada 12% ...
            // Nunca preenche 7% ou 12% apenas pela posição; sempre usa o rótulo do cabeçalho.
            const headers = cabecalhos.map(normCabecalho);
            const vals = valoresLinha.map(limpa);
            let preencheu = false;

            for (let i = 0; i < Math.min(headers.length, vals.length); i++) {
              const h = headers[i];
              const v = vals[i];
              if (!v || h.includes('tipo') || h === 'mva') continue;

              if (h.includes('original') && !h.includes('multiplicador')) {
                out.mva_original = v;
                preencheu = true;
                continue;
              }

              if (h.includes('ajustada') || h.includes('ajustado')) {
                if (/(^|[^0-9])4([^0-9]|$)/.test(h)) {
                  out.mva_ajustada_4 = v;
                  preencheu = true;
                  continue;
                }
                if (/(^|[^0-9])7([^0-9]|$)/.test(h)) {
                  out.mva_ajustada_7 = v;
                  preencheu = true;
                  continue;
                }
                if (/(^|[^0-9])12([^0-9]|$)/.test(h)) {
                  out.mva_ajustada_12 = v;
                  preencheu = true;
                  continue;
                }
              }
            }

            // Fallback controlado quando o cabeçalho veio como texto, mas não como linha de tabela.
            // Só usa posição se conseguir reconstruir a ordem exata a partir dos rótulos presentes.
            if (!preencheu) {
              const txt = normCabecalho(textoTabela || '');
              const ordem = ['Tipo de Cálculo'];
              if (txt.includes('original')) ordem.push('Original');
              if (/ajustada\\s*4/.test(txt)) ordem.push('Ajustada 4%');
              if (/ajustada\\s*7/.test(txt)) ordem.push('Ajustada 7%');
              if (/ajustada\\s*12/.test(txt)) ordem.push('Ajustada 12%');

              if (ordem.length === vals.length) {
                return preencherMvaPorCabecalho(ordem, vals, '');
              }
            }

            return preencheu;
          }

          const tables = Array.from(panel.querySelectorAll('table'));
          for (const table of tables) {
            const txtTabela = limpa(table.innerText || '');
            if (!txtTabela.includes('Tipo de Cálculo') && !/\bMVA\b/.test(txtTabela)) continue;

            const trs = Array.from(table.querySelectorAll('tr'));
            let cabecalhos = [];
            let linhaMva = [];

            for (const tr of trs) {
              const cells = Array.from(tr.querySelectorAll('td,th')).map(c => limpa(c.innerText)).filter(Boolean);
              if (!cells.length) continue;
              const primeira = normCabecalho(cells[0]);

              if (cells.some(c => normCabecalho(c).includes('tipo de calculo'))) {
                cabecalhos = cells;
              }

              if (primeira === 'mva') {
                linhaMva = cells;
              }
            }

            if (linhaMva.length) {
              if (cabecalhos.length && preencherMvaPorCabecalho(cabecalhos, linhaMva, txtTabela)) {
                return out;
              }

              // Última tentativa: reconstruir cabeçalhos pelo texto da tabela.
              if (preencherMvaPorCabecalho([], linhaMva, txtTabela)) {
                return out;
              }

              out.erro = 'Linha MVA encontrada, mas cabeçalhos não permitiram mapear Original/4/7/12 com segurança';
              return out;
            }
          }

          // Fallback por texto do painel, depois que ele estiver aberto.
          // Diferente da versão antiga, este fallback também respeita quais colunas existem.
          const txt = limpa(panel.innerText || '');
          const linhaTexto = txt.match(/MVA\\s+((?:[0-9]+(?:[,.][0-9]+)?%|-)(?:\\s+(?:[0-9]+(?:[,.][0-9]+)?%|-))*)/i);
          if (linhaTexto) {
            const valores = linhaTexto[1].split(/\\s+/).filter(Boolean);
            const cabecalhos = ['Tipo de Cálculo'];
            const txtNorm = normCabecalho(txt);
            if (txtNorm.includes('original')) cabecalhos.push('Original');
            if (/ajustada\\s*4/.test(txtNorm)) cabecalhos.push('Ajustada 4%');
            if (/ajustada\\s*7/.test(txtNorm)) cabecalhos.push('Ajustada 7%');
            if (/ajustada\\s*12/.test(txtNorm)) cabecalhos.push('Ajustada 12%');

            if (cabecalhos.length === valores.length + 1) {
              if (preencherMvaPorCabecalho(cabecalhos, ['MVA', ...valores], txt)) return out;
            }
          }

          out.erro = 'Linha MVA não encontrada no painel de alíquotas';
          return out;
        }
        """
    )
    return detalhe or {}


def _coletar_ipi_uma_vez(ctx, ncm: str) -> dict[str, str]:
    """Abre a aba IPI e retorna somente a linha do NCM exato pesquisado."""
    vazio = {
        "ipi_ncm": "",
        "ipi_descricao": "",
        "ipi_aliquota": "",
        "ipi_notas": "",
        "erro_ipi": "",
    }
    try:
        abas = ctx.get_by_role("tab", name="IPI", exact=True)
        if abas.count() > 0:
            abas.first.click(timeout=10000, force=True)
        else:
            ctx.locator("text=IPI").last.click(timeout=10000, force=True)

        ctx.wait_for_function(
            """
            () => {
              const txt = document.body ? (document.body.innerText || '') : '';
              return txt.includes('Alíquota IPI') && txt.includes('Descrição');
            }
            """,
            timeout=20000,
        )
        time.sleep(0.5)

        dados = ctx.evaluate(
            """
            (ncmAlvo) => {
              const limpa = s => (s || '').replace(/\\s+/g, ' ').trim();
              const digitos = s => limpa(s).replace(/\\D/g, '');
              const alvo = digitos(ncmAlvo);
              const tables = Array.from(document.querySelectorAll('table'));

              for (const table of tables) {
                const linhas = Array.from(table.querySelectorAll('tr'));
                if (!linhas.length) continue;
                const cab = Array.from(linhas[0].querySelectorAll('th,td')).map(c => limpa(c.innerText).toLowerCase());
                const idxNcm = cab.findIndex(h => h === 'ncm');
                const idxDesc = cab.findIndex(h => h.includes('descri'));
                const idxAliq = cab.findIndex(h => h.includes('alíquota ipi') || h.includes('aliquota ipi'));
                const idxNotas = cab.findIndex(h => h.includes('nota'));
                if (idxNcm < 0 || idxAliq < 0) continue;

                for (const tr of linhas.slice(1)) {
                  const cells = Array.from(tr.querySelectorAll('td,th')).map(c => limpa(c.innerText));
                  if (!cells.length || digitos(cells[idxNcm]) !== alvo) continue;
                  return {
                    ipi_ncm: cells[idxNcm] || '',
                    ipi_descricao: idxDesc >= 0 ? (cells[idxDesc] || '') : '',
                    ipi_aliquota: cells[idxAliq] || '',
                    ipi_notas: idxNotas >= 0 ? (cells[idxNotas] || '') : '',
                    erro_ipi: ''
                  };
                }
              }
              return {erro_ipi: 'NCM exato não encontrado na tabela da aba IPI'};
            }
            """,
            ncm,
        ) or {}
        vazio.update(dados)
    except Exception as e:
        vazio["erro_ipi"] = f"{type(e).__name__}: {e}"
    return vazio


def coletar_ipi(ctx, ncm: str) -> dict[str, str]:
    """Tenta abrir e ler a aba IPI até três vezes antes de registrar aviso."""
    ultimo = {}
    for tentativa in range(1, 4):
        ultimo = _coletar_ipi_uma_vez(ctx, ncm)
        if not ultimo.get("erro_ipi"):
            return ultimo
        if tentativa < 3:
            log(
                f"    [RETRY IPI] Tentativa {tentativa}/3 falhou: "
                f"{ultimo.get('erro_ipi')}. Tentando novamente..."
            )
            fechar_modais_bloqueadores(ctx)
            time.sleep(1.0)
    ultimo["erro_ipi"] = f"Falhou após 3 tentativas. Último erro: {ultimo.get('erro_ipi', '')}"
    return ultimo


def _contexto_pis_cofins(page):
    """Localiza o documento que contém o formulário antigo de PIS/COFINS."""
    deadline = time.time() + 30
    while time.time() < deadline:
        candidatos = [page, *page.frames]
        for candidato in candidatos:
            try:
                if candidato.locator("#inpCodigoNcm").count() > 0:
                    return candidato
            except Exception:
                pass
        time.sleep(0.4)
    raise RuntimeError("Formulário de busca de PIS/COFINS não encontrado.")


def _consultar_pis_cofins_uma_vez(page, ncm: str) -> dict[str, str]:
    """Pesquisa o NCM e coleta PIS/COFINS cumulativo e não cumulativo."""
    saida = {
        "pis_cumulativo": "",
        "cofins_cumulativo": "",
        "pis_nao_cumulativo": "",
        "cofins_nao_cumulativo": "",
        "erro_pis_cofins": "",
    }
    try:
        page.goto(PIS_COFINS_URL, wait_until="domcontentloaded", timeout=60000)
        ctx = _contexto_pis_cofins(page)

        campo = ctx.locator("#inpCodigoNcm").first
        campo.fill(ncm, timeout=10000)
        radio_ncm = ctx.locator("#optCodigoNcm").first
        if radio_ncm.count() > 0:
            try:
                radio_ncm.check(timeout=5000, force=True)
            except Exception:
                radio_ncm.click(timeout=5000, force=True)

        pesquisar = ctx.get_by_role("button", name=re.compile(r"pesquisar", re.I)).first
        if pesquisar.count() == 0:
            pesquisar = ctx.locator("input[type='submit'], button:has-text('Pesquisar')").first
        pesquisar.click(timeout=10000, force=True)

        ctx.wait_for_function(
            """
            () => Array.from(document.querySelectorAll('table tr')).some(tr => {
              const t = (tr.innerText || '').replace(/\\s+/g, ' ').trim();
              return /\\d{4}\\.\\d{2}\\.\\d{2}/.test(t) && tr.querySelector('input[type="radio"]');
            })
            """,
            timeout=30000,
        )

        selecionou = ctx.evaluate(
            """
            (ncmAlvo) => {
              const digitos = s => (s || '').replace(/\\D/g, '');
              const alvo = digitos(ncmAlvo);
              for (const tr of Array.from(document.querySelectorAll('table tr'))) {
                const cells = Array.from(tr.querySelectorAll('td,th'));
                const ncmCell = cells.find(c => digitos(c.innerText) === alvo);
                if (!ncmCell) continue;
                const radio = tr.querySelector('input[type="radio"]');
                if (!radio) continue;
                radio.click();
                return true;
              }
              return false;
            }
            """,
            ncm,
        )
        if not selecionou:
            raise RuntimeError("NCM exato não encontrado na tela de seleção do PIS/COFINS.")

        deadline = time.time() + 30
        ctx_resultado = None
        while time.time() < deadline:
            for candidato in [page, *page.frames]:
                try:
                    texto = candidato.locator("body").inner_text(timeout=1000)
                    if "Regime Cumulativo" in texto and "Regime Não Cumulativo" in texto:
                        ctx_resultado = candidato
                        break
                except Exception:
                    pass
            if ctx_resultado:
                break
            time.sleep(0.4)
        if ctx_resultado is None:
            raise RuntimeError("Tabela de alíquotas de PIS/COFINS não apareceu.")

        dados = ctx_resultado.evaluate(
            """
            () => {
              const limpa = s => (s || '').replace(/\\s+/g, ' ').trim();
              const norm = s => limpa(s).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
              // Existem outras tabelas de benefícios fiscais depois da tabela
              // principal. Retorna a primeira tabela completa para não deixar
              // uma tabela posterior sobrescrever as alíquotas gerais.
              for (const table of Array.from(document.querySelectorAll('table'))) {
                const out = {};
                const textoTabela = norm(table.innerText || '');
                if (!textoTabela.includes('regime de tributacao')
                    || !textoTabela.includes('pis')
                    || !textoTabela.includes('cofins')) continue;

                for (const tr of Array.from(table.querySelectorAll('tr'))) {
                  const cells = Array.from(tr.querySelectorAll('td,th')).map(c => limpa(c.innerText));
                  if (cells.length < 3) continue;
                  const regime = norm(cells[0]);
                  if (regime === 'regime cumulativo') {
                    out.pis_cumulativo = cells[1] || '';
                    out.cofins_cumulativo = cells[2] || '';
                  } else if (regime === 'regime nao cumulativo') {
                    out.pis_nao_cumulativo = cells[1] || '';
                    out.cofins_nao_cumulativo = cells[2] || '';
                  }
                }

                if (out.pis_cumulativo && out.cofins_cumulativo
                    && out.pis_nao_cumulativo && out.cofins_nao_cumulativo) {
                  return out;
                }
              }
              return {};
            }
            """
        ) or {}
        saida.update(dados)
        if not all(saida[k] for k in (
            "pis_cumulativo", "cofins_cumulativo",
            "pis_nao_cumulativo", "cofins_nao_cumulativo",
        )):
            saida["erro_pis_cofins"] = "Tabela encontrada, mas uma ou mais alíquotas não foram identificadas."
    except Exception as e:
        saida["erro_pis_cofins"] = f"{type(e).__name__}: {e}"
    return saida


def consultar_pis_cofins(page, ncm: str) -> dict[str, str]:
    """Refaz toda a navegação federal quando a página antiga trava."""
    ultimo = {}
    for tentativa in range(1, 4):
        ultimo = _consultar_pis_cofins_uma_vez(page, ncm)
        if not ultimo.get("erro_pis_cofins"):
            return ultimo
        if tentativa < 3:
            log(
                f"    [RETRY PIS/COFINS] Tentativa {tentativa}/3 falhou: "
                f"{ultimo.get('erro_pis_cofins')}. Recarregando..."
            )
            try:
                page.reload(wait_until="domcontentloaded", timeout=60000)
            except Exception:
                pass
            time.sleep(1.0)
    ultimo["erro_pis_cofins"] = (
        f"Falhou após 3 tentativas. Último erro: {ultimo.get('erro_pis_cofins', '')}"
    )
    return ultimo


def aplicar_dados_federais(
    linha: ResultadoLinha,
    ipi: dict[str, str],
    pis_cofins: dict[str, str],
):
    for campo in (
        "ipi_ncm", "ipi_descricao", "ipi_aliquota", "ipi_notas", "erro_ipi",
        "pis_cumulativo", "cofins_cumulativo",
        "pis_nao_cumulativo", "cofins_nao_cumulativo", "erro_pis_cofins",
    ):
        fonte = ipi if campo.startswith("ipi") or campo == "erro_ipi" else pis_cofins
        setattr(linha, campo, fonte.get(campo, ""))

    if linha.status == "SUCESSO" and (linha.erro_ipi or linha.erro_pis_cofins):
        linha.status = "SUCESSO_COM_AVISO"

def salvar_debug(page, ctx, debug_dir: Path, prefixo: str, exc: Exception | None = None):
    debug_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    base = debug_dir / f"{ts}_{prefixo}"
    try:
        page.screenshot(path=str(base.with_suffix(".png")), full_page=True)
    except Exception:
        pass
    try:
        html = ctx.content() if hasattr(ctx, "content") else page.content()
        base.with_suffix(".html").write_text(html, encoding="utf-8")
    except Exception:
        pass
    if exc is not None:
        base.with_suffix(".txt").write_text("".join(traceback.format_exception(exc)), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Robô Econet ICMS-ST, IPI e PIS/COFINS via Chrome CDP")
    parser.add_argument("--entrada", required=True, help="Planilha de entrada com coluna NCM")
    parser.add_argument("--saida", required=True, help="Planilha Excel de saída")
    parser.add_argument("--cdp-url", default="http://127.0.0.1:9222", help="URL CDP do Chrome aberto pelo .bat")
    parser.add_argument(
        "--ufs",
        default="",
        help="UFs de destino separadas por vírgula. Origem fixa: SP. Vazio = todos os Estados.",
    )
    parser.add_argument("--retomar", action="store_true", help="Não refaz combinações já salvas no Excel de saída")
    parser.add_argument("--limite-ncms", type=int, default=0, help="Limita quantidade de NCMs para teste")
    parser.add_argument("--debug-dir", default="debug_econet_v9", help="Pasta para prints/html em caso de erro")
    parser.add_argument("--usar-iframe", action="store_true", help="Não abrir app direto; tenta usar iframe alvo do site novo")
    args = parser.parse_args()

    entrada = Path(args.entrada).resolve()
    saida = Path(args.saida).resolve()
    debug_dir = Path(args.debug_dir).resolve()

    if not entrada.exists():
        raise FileNotFoundError(f"Planilha de entrada não encontrada: {entrada}")

    ncms = ler_ncms(entrada)
    if args.limite_ncms and args.limite_ncms > 0:
        ncms = ncms[: args.limite_ncms]
    if not ncms:
        raise RuntimeError("Nenhum NCM encontrado na planilha de entrada.")

    ufs = [u.strip().upper() for u in args.ufs.split(",") if u.strip()] if args.ufs else UFS_PADRAO
    ufs = [u for u in ufs if u]

    saida_excel = SaidaExcel(saida, retomar=args.retomar)
    total = len(ncms) * len(ufs)
    log(f"[INICIO] Origem: {UF_ORIGEM} | NCMs: {len(ncms)} | Destinos: {len(ufs)} | Pesquisas-base: {total}")
    log(f"[SAIDA] {saida}")

    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(args.cdp_url)
        if not browser.contexts:
            raise RuntimeError("Conectei no CDP, mas não encontrei contexto do navegador.")
        context = browser.contexts[0]
        page = obter_pagina_ativa(context)
        contador = 0
        for ncm in ncms:
            log(f"\n[NCM] Iniciando {ncm}")
            linhas_ncm: list[ResultadoLinha] = []
            dados_ipi = {
                "ipi_ncm": "", "ipi_descricao": "", "ipi_aliquota": "", "ipi_notas": "",
                "erro_ipi": "",
            }
            ipi_coletado = False

            # A consulta federal anterior muda a página. Reabre a Lista ST a cada NCM.
            ctx = abrir_lista_st(page, preferir_direto=not args.usar_iframe)
            esperar_tela_pesquisa(ctx)

            for uf in ufs:
                contador += 1
                log(f"\n[{contador}/{total}] Origem={UF_ORIGEM} | Destino={uf} | NCM={ncm}")

                try:
                    linhas = executar_pesquisa(page, ctx, uf, ncm)
                    log(f"    [RESULTADO] Segmentos encontrados: {len(linhas)}")

                    if not linhas:
                        salvar_debug(page, ctx, debug_dir, f"sem_resultado_{ncm}_{uf}")
                        if not saida_excel.ja_feito(ncm, uf):
                            linhas_ncm.append(ResultadoLinha(
                                data_execucao=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                                ncm_entrada=ncm,
                                uf_origem=UF_ORIGEM,
                                uf_destino=uf,
                                status="SEM_RESULTADO",
                                erro_icms="0 segmentos encontrados.",
                            ))
                        continue

                    for linha in linhas:
                        if saida_excel.ja_feito(ncm, uf, linha):
                            log(f"    [RETOMAR] Linha já salva: {linha.get('segmento_resultado', '')}")
                            continue

                        # Entrar no detalhe troca o componente. Reexecuta a busca para cada linha.
                        executar_pesquisa(page, ctx, uf, ncm)
                        log(f"    [SEGMENTO] Abrindo: {linha.get('segmento_resultado', '')}")
                        if not clicar_linha_resultado(ctx, linha):
                            raise RuntimeError(
                                "Não consegui abrir a linha exata: "
                                f"{linha.get('ncm_resultado', '')} | {linha.get('cest', '')} | "
                                f"{linha.get('segmento_resultado', '')}"
                            )

                        esperar_detalhe(ctx)
                        detalhe = extrair_detalhe(ctx)
                        if detalhe.get("erro"):
                            log(f"    [DETALHE] Aviso: {detalhe.get('erro')}")
                            salvar_debug(
                                page,
                                ctx,
                                debug_dir,
                                f"aviso_detalhe_{ncm}_{uf}_{linha.get('cest', '')}",
                            )

                        if not ipi_coletado:
                            log("    [IPI] Coletando a linha exata do NCM...")
                            dados_ipi = coletar_ipi(ctx, ncm)
                            ipi_coletado = not bool(dados_ipi.get("erro_ipi"))
                            if dados_ipi.get("erro_ipi"):
                                log(f"    [IPI] Aviso: {dados_ipi['erro_ipi']}")

                        linhas_ncm.append(ResultadoLinha(
                            data_execucao=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                            ncm_entrada=ncm,
                            uf_origem=UF_ORIGEM,
                            uf_destino=uf,
                            status="SUCESSO" if not detalhe.get("erro") else "SUCESSO_COM_AVISO",
                            erro_icms=detalhe.get("erro", ""),
                            ncm_resultado=linha.get("ncm_resultado", ""),
                            cest=linha.get("cest", ""),
                            segmento_resultado=linha.get("segmento_resultado", ""),
                            descricao_resultado=linha.get("descricao_resultado", ""),
                            uf_detalhe=detalhe.get("uf_detalhe", ""),
                            ncm_detalhe=detalhe.get("ncm_detalhe", ""),
                            descricao_detalhe=detalhe.get("descricao_detalhe", ""),
                            aliquota_interna=detalhe.get("aliquota_interna", ""),
                            fundo=detalhe.get("fundo", ""),
                            aliquota_efetiva=detalhe.get("aliquota_efetiva", ""),
                            mva_original=detalhe.get("mva_original", ""),
                            mva_ajustada_4=detalhe.get("mva_ajustada_4", ""),
                            mva_ajustada_7=detalhe.get("mva_ajustada_7", ""),
                            mva_ajustada_12=detalhe.get("mva_ajustada_12", ""),
                        ))

                except KeyboardInterrupt:
                    log("\n[PARADO] Interrompido pelo usuário.")
                    raise
                except Exception as e:
                    log(f"    [ERRO] {type(e).__name__}: {e}")
                    salvar_debug(page, ctx, debug_dir, f"erro_{ncm}_{uf}", e)
                    if not saida_excel.ja_feito(ncm, uf):
                        linhas_ncm.append(ResultadoLinha(
                            data_execucao=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                            ncm_entrada=ncm,
                            uf_origem=UF_ORIGEM,
                            uf_destino=uf,
                            status="ERRO",
                            erro_icms=f"{type(e).__name__}: {e}",
                        ))
                    # Um erro não deve deixar chips ou modais contaminando a UF seguinte.
                    try:
                        ctx.goto(APP_URL, wait_until="domcontentloaded", timeout=60000)
                        ctx.wait_for_selector(".barra-pesquisa-st", timeout=60000)
                        fechar_modais_bloqueadores(ctx)
                    except Exception:
                        pass
                    continue

            if not linhas_ncm:
                log("    [RETOMAR] Todas as linhas deste NCM já estavam salvas.")
                continue

            if not ipi_coletado and not dados_ipi.get("erro_ipi"):
                dados_ipi["erro_ipi"] = "Não houve detalhe de ICMS-ST disponível para abrir a aba IPI."

            log(f"\n[PIS/COFINS] Consultando NCM {ncm}...")
            dados_pis_cofins = consultar_pis_cofins(page, ncm)
            if dados_pis_cofins.get("erro_pis_cofins"):
                log(f"    [PIS/COFINS] Aviso: {dados_pis_cofins['erro_pis_cofins']}")

            for resultado in linhas_ncm:
                aplicar_dados_federais(resultado, dados_ipi, dados_pis_cofins)
                saida_excel.append(resultado)
            log(f"    [OK] {len(linhas_ncm)} linha(s) salva(s) no Excel para o NCM {ncm}.")

    log("\n[FIM] Robô finalizado.")
    log(f"[ARQUIVO] {saida}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
