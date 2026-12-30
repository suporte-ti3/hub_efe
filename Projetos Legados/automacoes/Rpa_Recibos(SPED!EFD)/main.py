import os
import re
import unicodedata
from pathlib import Path

import pandas as pd
import fitz  # PyMuPDF
import tkinter as tk
from tkinter import messagebox, filedialog, simpledialog
from tkinter import ttk
from rapidfuzz import fuzz, process


# =========================
# CONFIGURAÇÕES GERAIS
# =========================
CLIENTES_DIR = r'Z:\Comum\Clientes'
SHEET_NAME = 'IMPOSTOS E OBRIGAÇÕES'
NOME_ARQUIVO_MATCH = 'resultado_match_clientes.xlsx'

ABA_ENCONTRADOS = "Encontrados"
ABA_REVISAR = "Revisar_Manual"
ABA_NAO_ENCONTRADOS = "Nao_Encontrados"

COLUNA_CLIENTE = "cliente"
COLUNA_PASTA = "pasta encontrada"

NOMES_PASTA_OBRIGACOES = {
    "efd": [
        "EFD CONTRIBUIÇÕES",
        "EFD CONTRIBUICAO",
        "EFD CONTRIBUICOES",
    ],
    "sped": [
        "SPED ICMS IPI",
    ],
}

CAMINHO_FIXO_ATE_OBRIGACOES = ["TRIBUTARIO", "OBRIGAÇÕES ACESSÓRIAS"]

NOME_ABA_RESULTADOS = "Resultados"
NOME_ABA_LOGS = "Logs"

PALAVRAS_IRRELEVANTES = {
    "LTDA", "ME", "EIRELI", "S", "A", "SA", "EPP",
    "EMPRESA", "GRUPO", "HOLDING", "INDUSTRIA", "COMERCIO",
    "SERVICOS", "CONSORTE", "CONSORCIO", "DE", "DA", "DO", "DAS", "DOS"
}

LIMITE_MATCH_AUTOMATICO = 90
LIMITE_REVISAO_MANUAL = 80

COLUNAS_MATCH = [
    "cliente",
    "pasta encontrada",
    "score",
    "tipo de match ou motivo de nao encontrado"
]

MODO_TESTE = False
LIMITE_TESTE = 3


# =========================
# UI DE FEEDBACK
# =========================
class ProgressUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Consulta de Obrigações")
        self.root.geometry("900x520")
        self.root.minsize(700, 420)

        self.frame = ttk.Frame(self.root, padding=10)
        self.frame.pack(fill="both", expand=True)

        self.label_status = ttk.Label(self.frame, text="Preparando...", font=("Segoe UI", 10, "bold"))
        self.label_status.pack(anchor="w", pady=(0, 8))

        self.progress = ttk.Progressbar(self.frame, orient="horizontal", mode="determinate")
        self.progress.pack(fill="x", pady=(0, 8))

        self.label_progress = ttk.Label(self.frame, text="0 / 0")
        self.label_progress.pack(anchor="w", pady=(0, 8))

        self.text = tk.Text(self.frame, wrap="word", height=20)
        self.text.pack(fill="both", expand=True, side="left")

        self.scroll = ttk.Scrollbar(self.frame, orient="vertical", command=self.text.yview)
        self.scroll.pack(side="right", fill="y")
        self.text.configure(yscrollcommand=self.scroll.set)

        self.root.update_idletasks()
        self.root.update()

    def log(self, mensagem: str):
        self.text.insert("end", str(mensagem) + "\n")
        self.text.see("end")
        self.root.update_idletasks()
        self.root.update()

    def set_status(self, mensagem: str):
        self.label_status.config(text=mensagem)
        self.root.update_idletasks()
        self.root.update()

    def set_progress(self, atual: int, total: int):
        total = max(total, 1)
        self.progress["maximum"] = total
        self.progress["value"] = atual
        self.label_progress.config(text=f"{atual} / {total}")
        self.root.update_idletasks()
        self.root.update()

    def finalizar(self, mensagem: str = "Processo concluído."):
        self.set_status(mensagem)
        self.log(mensagem)


UI = None


def log(mensagem: str):
    global UI
    if UI is not None:
        UI.log(mensagem)


def set_status(mensagem: str):
    global UI
    if UI is not None:
        UI.set_status(mensagem)


def set_progress(atual: int, total: int):
    global UI
    if UI is not None:
        UI.set_progress(atual, total)


# =========================
# POPUPS DE SELEÇÃO
# =========================
def criar_root_oculta():
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    return root


def selecionar_arquivo_consulta() -> str:
    root = criar_root_oculta()
    caminho = filedialog.askopenfilename(
        title="Selecione a planilha de consulta",
        filetypes=[
            ("Arquivos Excel", "*.xlsx *.xlsm *.xls"),
            ("Todos os arquivos", "*.*")
        ],
        parent=root
    )
    root.destroy()

    if not caminho:
        raise SystemExit("Nenhuma planilha de consulta foi selecionada.")

    return caminho


def selecionar_pasta_salvar_match() -> str:
    root = criar_root_oculta()
    pasta = filedialog.askdirectory(
        title="Selecione a pasta onde o arquivo de match será salvo",
        parent=root
    )
    root.destroy()

    if not pasta:
        raise SystemExit("Nenhuma pasta para salvar o match foi selecionada.")

    return pasta


def selecionar_pasta_resultados() -> str:
    root = criar_root_oculta()
    pasta = filedialog.askdirectory(
        title="Selecione a pasta onde será criada a pasta 'consulta obrigações'",
        parent=root
    )
    root.destroy()

    if not pasta:
        raise SystemExit("Nenhuma pasta para os resultados foi selecionada.")

    return pasta


def selecionar_anos_consulta() -> list[str]:
    root = criar_root_oculta()
    entrada = simpledialog.askstring(
        "Ano(s) da consulta",
        "Digite o ano ou intervalo de anos.\nExemplos:\n2026\n2025-2026\n2024-2026",
        parent=root
    )
    root.destroy()

    if not entrada:
        raise SystemExit("Nenhum ano foi informado.")

    entrada = str(entrada).strip().replace(" ", "")

    if re.fullmatch(r"\d{4}", entrada):
        return [entrada]

    if re.fullmatch(r"\d{4}-\d{4}", entrada):
        ano_inicial, ano_final = entrada.split("-")
        ano_inicial = int(ano_inicial)
        ano_final = int(ano_final)

        if ano_inicial > ano_final:
            raise SystemExit("Intervalo de anos inválido. O ano inicial não pode ser maior que o ano final.")

        return [str(ano) for ano in range(ano_inicial, ano_final + 1)]

    raise SystemExit("Formato inválido. Use, por exemplo: 2026 ou 2024-2026.")


def criar_popup_confirmacao(cliente: str, pasta_encontrada: str) -> bool:
    root = criar_root_oculta()

    mensagem = (
        f"Cliente:\n{cliente}\n\n"
        f"Pasta encontrada:\n{pasta_encontrada}\n\n"
        f"Deseja confirmar este cliente para processamento?"
    )

    resposta = messagebox.askyesno(
        "Confirmar cliente da aba Revisar_Manual",
        mensagem,
        parent=root
    )
    root.destroy()
    return resposta


# =========================
# UTILITÁRIOS GERAIS
# =========================
def sanitizar_nome_arquivo(nome: str) -> str:
    nome = str(nome).strip()
    nome = re.sub(r'[\\/:*?"<>|]+', "_", nome)
    nome = re.sub(r"\s+", " ", nome)
    return nome[:180]


def normalizar_espacos(texto: str) -> str:
    return re.sub(r"\s+", " ", texto).strip()


def normalizar_nome(nome: str) -> str:
    if pd.isna(nome) or not str(nome).strip():
        return ""

    nome = str(nome).strip().upper()
    nome = unicodedata.normalize("NFKD", nome)
    nome = "".join(c for c in nome if not unicodedata.combining(c))
    nome = re.sub(r"[^A-Z0-9]", " ", nome)
    partes = [p for p in nome.split() if p not in PALAVRAS_IRRELEVANTES]
    return " ".join(partes)


def normalizar_texto_comparacao(texto: str) -> str:
    if texto is None:
        return ""
    texto = str(texto).strip().upper()
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = re.sub(r"\s+", " ", texto)
    return texto


def obter_pasta_saida_resultados(pasta_base_resultados: str) -> Path:
    pasta_base = Path(pasta_base_resultados).resolve()
    pasta_saida = pasta_base / "consulta obrigações"
    pasta_saida.mkdir(parents=True, exist_ok=True)
    return pasta_saida


def nome_parece_mes_ano(nome: str) -> bool:
    return bool(re.fullmatch(r"\d{2}\.\d{4}", str(nome).strip()))


def mes_ano_pertence_aos_anos(nome_pasta: str, anos_desejados: list[str]) -> bool:
    nome = str(nome_pasta).strip()

    if not re.fullmatch(r"\d{2}\.\d{4}", nome):
        return False

    ano_pasta = nome.split(".")[1]
    return ano_pasta in anos_desejados


def listar_subpastas(caminho: Path) -> list[Path]:
    if not caminho.exists() or not caminho.is_dir():
        return []
    return sorted([p for p in caminho.iterdir() if p.is_dir()], key=lambda x: x.name)


def listar_pdfs_recibo(caminho: Path) -> list[Path]:
    if not caminho.exists() or not caminho.is_dir():
        return []
    return sorted(
        [
            p for p in caminho.iterdir()
            if p.is_file() and p.suffix.lower() == ".pdf" and "recibo" in p.name.lower()
        ],
        key=lambda x: x.name
    )


# =========================
# ETAPA 1 - GERAÇÃO DO MATCH
# =========================
def carregar_clientes_pastas(clientes_dir: str) -> list[str]:
    return os.listdir(clientes_dir)


def carregar_clientes_excel(arquivo_excel: str, sheet_name: str) -> list:
    df = pd.read_excel(arquivo_excel, sheet_name=sheet_name)
    return df["EMPRESA"].tolist()


def processar_pastas(clientes: list[str]) -> list[dict]:
    pastas_processadas = []

    for pasta in clientes:
        pasta_norm = normalizar_nome(pasta)
        if pasta_norm:
            pastas_processadas.append({
                "pasta_original": pasta,
                "pasta_normalizada": pasta_norm
            })

    return pastas_processadas


def criar_registro_match(cliente, pasta_encontrada, score, descricao):
    return {
        "cliente": cliente,
        "pasta encontrada": pasta_encontrada,
        "score": score,
        "tipo de match ou motivo de nao encontrado": descricao
    }


def tentar_match_parcial(cliente: str, cliente_norm: str, pastas_processadas: list[dict]):
    for item_pasta in pastas_processadas:
        pasta_original = item_pasta["pasta_original"]
        pasta_norm = item_pasta["pasta_normalizada"]

        if cliente_norm in pasta_norm:
            return True, criar_registro_match(
                cliente, pasta_original, 100,
                "MATCH PARCIAL (cliente dentro da pasta)"
            )

    return False, None


def tentar_match_parcial_inverso(cliente: str, cliente_norm: str, pastas_processadas: list[dict]):
    for item_pasta in pastas_processadas:
        pasta_original = item_pasta["pasta_original"]
        pasta_norm = item_pasta["pasta_normalizada"]

        if pasta_norm in cliente_norm:
            return True, criar_registro_match(
                cliente, pasta_original, 100,
                "MATCH PARCIAL (pasta dentro do cliente)"
            )

    return False, None


def tentar_match_similaridade(cliente: str, cliente_norm: str, pastas_processadas: list[dict]):
    lista_pastas_normalizadas = [p["pasta_normalizada"] for p in pastas_processadas]

    melhor_resultado = process.extractOne(
        cliente_norm,
        lista_pastas_normalizadas,
        scorer=fuzz.token_set_ratio
    )

    if not melhor_resultado:
        return "nao_encontrado", criar_registro_match(
            cliente, "", "", "Nenhum resultado de similaridade"
        )

    _, score, indice = melhor_resultado
    melhor_pasta_original = pastas_processadas[indice]["pasta_original"]

    if score >= LIMITE_MATCH_AUTOMATICO:
        return "encontrado", criar_registro_match(
            cliente, melhor_pasta_original, score, "SIMILARIDADE AUTOMÁTICA"
        )

    if score >= LIMITE_REVISAO_MANUAL:
        return "revisar", criar_registro_match(
            cliente, melhor_pasta_original, score, "REVISAR MANUALMENTE"
        )

    return "nao_encontrado", criar_registro_match(
        cliente,
        melhor_pasta_original,
        score,
        f"Similaridade abaixo do limite ({score})"
    )


def processar_cliente_match(cliente: str, pastas_processadas: list[dict]):
    cliente_norm = normalizar_nome(cliente)

    if not cliente_norm:
        return "nao_encontrado", criar_registro_match(
            cliente, "", "", "Nome vazio ou inválido"
        )

    encontrou, registro = tentar_match_parcial(cliente, cliente_norm, pastas_processadas)
    if encontrou:
        return "encontrado", registro

    encontrou, registro = tentar_match_parcial_inverso(cliente, cliente_norm, pastas_processadas)
    if encontrou:
        return "encontrado", registro

    return tentar_match_similaridade(cliente, cliente_norm, pastas_processadas)


def processar_todos_clientes_match(array_clientes: list, pastas_processadas: list[dict]):
    encontrados = []
    revisar_manual = []
    nao_encontrados = []

    total = len(array_clientes)

    for i, cliente in enumerate(array_clientes, start=1):
        status, registro = processar_cliente_match(cliente, pastas_processadas)

        if status == "encontrado":
            encontrados.append(registro)
            log(
                f"Cliente encontrado: {registro['cliente']} -> Pasta: "
                f"{registro['pasta encontrada']} "
                f"[{registro['tipo de match ou motivo de nao encontrado']}]"
            )
        elif status == "revisar":
            revisar_manual.append(registro)
            log(
                f"Possível match: {registro['cliente']} -> Pasta: "
                f"{registro['pasta encontrada']} [REVISAR {registro['score']}]"
            )
        else:
            nao_encontrados.append(registro)
            log(
                f"Cliente não encontrado: {registro['cliente']} "
                f"[{registro['tipo de match ou motivo de nao encontrado']}]"
            )

        set_status("Gerando arquivo de match...")
        set_progress(i, total)

    return encontrados, revisar_manual, nao_encontrados


def exportar_match(arquivo_saida: str, encontrados: list, revisar_manual: list, nao_encontrados: list):
    df_encontrados = pd.DataFrame(encontrados, columns=COLUNAS_MATCH)
    df_revisar = pd.DataFrame(revisar_manual, columns=COLUNAS_MATCH)
    df_nao_encontrados = pd.DataFrame(nao_encontrados, columns=COLUNAS_MATCH)

    with pd.ExcelWriter(arquivo_saida, engine="openpyxl") as writer:
        df_encontrados.to_excel(writer, sheet_name=ABA_ENCONTRADOS, index=False)
        df_revisar.to_excel(writer, sheet_name=ABA_REVISAR, index=False)
        df_nao_encontrados.to_excel(writer, sheet_name=ABA_NAO_ENCONTRADOS, index=False)

    return df_encontrados, df_revisar, df_nao_encontrados


def gerar_arquivo_match(arquivo_excel: str, arquivo_match: str):
    clientes_pastas = carregar_clientes_pastas(CLIENTES_DIR)
    array_clientes = carregar_clientes_excel(arquivo_excel, SHEET_NAME)
    pastas_processadas = processar_pastas(clientes_pastas)

    encontrados, revisar_manual, nao_encontrados = processar_todos_clientes_match(
        array_clientes,
        pastas_processadas
    )

    df_encontrados, df_revisar, df_nao_encontrados = exportar_match(
        arquivo_match,
        encontrados,
        revisar_manual,
        nao_encontrados
    )

    log("=" * 50)
    log(f"Planilha de consulta: {arquivo_excel}")
    log(f"Total de clientes na consulta: {len(array_clientes)}")
    log(f"Total de clientes encontrados automaticamente: {len(df_encontrados)}")
    log(f"Total para revisão manual: {len(df_revisar)}")
    log(f"Total não encontrados: {len(df_nao_encontrados)}")
    log(f"Arquivo de match salvo em: {arquivo_match}")
    log("=" * 50)

    return arquivo_match


# =========================
# ETAPA 2 - LEITURA DOS PDFs
# =========================
def ler_blocos_pdf(caminho_pdf: Path) -> list[dict]:
    blocos_saida = []

    with fitz.open(caminho_pdf) as doc:
        for num_pagina, pagina in enumerate(doc, start=1):
            blocos = pagina.get_text("blocks")
            for bloco in blocos:
                x0, y0, x1, y1, texto, *_ = bloco
                if texto and texto.strip():
                    blocos_saida.append({
                        "pagina": num_pagina,
                        "x0": x0,
                        "y0": y0,
                        "x1": x1,
                        "y1": y1,
                        "texto": texto.strip()
                    })

    return blocos_saida


def normalizar_texto_bloco(texto: str) -> str:
    return re.sub(r"\s+", " ", str(texto)).strip()


def limpar_numero_recibo(valor: str) -> str:
    valor = valor.upper()
    valor = re.sub(r"[^A-Z0-9.\-]", "", valor)
    return valor.strip(".-")


def extrair_periodo_apuracao(caminho_pdf: Path) -> str:
    blocos = ler_blocos_pdf(caminho_pdf)

    for bloco in sorted(blocos, key=lambda b: (b["pagina"], b["y0"], b["x0"])):
        texto = normalizar_texto_bloco(bloco["texto"])
        match = re.search(
            r"(\d{2}/\d{2}/\d{4}\s*a\s*\d{2}/\d{2}/\d{4})",
            texto,
            flags=re.IGNORECASE
        )
        if match:
            return normalizar_espacos(match.group(1))

    return ""


def extrair_data_hora_recebimento(caminho_pdf: Path) -> str:
    blocos = ler_blocos_pdf(caminho_pdf)

    bloco_receptor = None
    for bloco in blocos:
        texto = normalizar_texto_bloco(bloco["texto"])
        texto_upper = texto.upper()
        if "AGENTE RECEPTOR SERPRO" in texto_upper:
            bloco_receptor = bloco
            break

    if not bloco_receptor:
        for bloco in blocos:
            texto = normalizar_texto_bloco(bloco["texto"])
            if "ESCRITURAÇÃO RECEBIDA VIA INTERNET" in texto.upper():
                bloco_receptor = bloco
                break

    if not bloco_receptor:
        return ""

    candidatos = []
    for bloco in blocos:
        if bloco["pagina"] != bloco_receptor["pagina"]:
            continue

        texto = normalizar_texto_bloco(bloco["texto"])
        tem_data = re.search(r"\d{2}/\d{2}/\d{4}", texto)
        tem_hora = re.search(r"\d{2}:\d{2}:\d{2}", texto)

        if tem_data or tem_hora:
            dist_y = abs(bloco["y0"] - bloco_receptor["y0"])
            dist_x = abs(bloco["x0"] - bloco_receptor["x0"])
            score = dist_y + (dist_x / 10)
            candidatos.append((score, texto))

    candidatos.sort(key=lambda x: x[0])

    data = ""
    hora = ""

    for _, texto in candidatos:
        if not data:
            m_data = re.search(r"\d{2}/\d{2}/\d{4}", texto)
            if m_data:
                data = m_data.group(0)

        if not hora:
            m_hora = re.search(r"\d{2}:\d{2}:\d{2}", texto)
            if m_hora:
                hora = m_hora.group(0)

        if data and hora:
            return f"{data} às {hora}"

    return ""


def extrair_numero_recibo(caminho_pdf: Path) -> str:
    blocos = ler_blocos_pdf(caminho_pdf)

    bloco_rotulo = None
    for bloco in blocos:
        texto = normalizar_texto_bloco(bloco["texto"])
        texto_upper = texto.upper()
        if "NÚMERO DO RECIBO" in texto_upper or "NUMERO DO RECIBO" in texto_upper:
            bloco_rotulo = bloco
            break

    if bloco_rotulo:
        candidatos = []
        for bloco in blocos:
            if bloco["pagina"] != bloco_rotulo["pagina"]:
                continue

            texto = normalizar_texto_bloco(bloco["texto"])
            texto_upper = texto.upper()

            if "NÚMERO DO RECIBO" in texto_upper or "NUMERO DO RECIBO" in texto_upper:
                continue

            abaixo = bloco["y0"] >= bloco_rotulo["y0"] - 5
            perto_horizontal = abs(bloco["x0"] - bloco_rotulo["x0"]) < 260

            if abaixo and perto_horizontal:
                texto_limpo = limpar_numero_recibo(texto)
                if "." in texto_limpo and "-" in texto_limpo:
                    dist_y = abs(bloco["y0"] - bloco_rotulo["y1"])
                    candidatos.append((dist_y, texto_limpo))

        candidatos.sort(key=lambda x: x[0])

        for _, texto in candidatos:
            match = re.search(r"([A-F0-9]{2}(?:\.[A-F0-9]{2}){8,80}-\d+)", texto)
            if match:
                return match.group(1)

        texto_unido = "".join([t for _, t in candidatos])
        match = re.search(r"([A-F0-9]{2}(?:\.[A-F0-9]{2}){8,80}-\d+)", texto_unido)
        if match:
            return match.group(1)

    with fitz.open(caminho_pdf) as doc:
        if len(doc) == 0:
            return ""

        pagina = doc[0]
        rect = pagina.rect

        x0 = 0
        y0 = rect.height * 0.72
        x1 = rect.width * 0.48
        y1 = rect.height * 0.98

        texto_area = pagina.get_text("text", clip=fitz.Rect(x0, y0, x1, y1))
        texto_area = limpar_numero_recibo(texto_area)

        match = re.search(r"([A-F0-9]{2}(?:\.[A-F0-9]{2}){8,80}-\d+)", texto_area)
        if match:
            return match.group(1)

    with fitz.open(caminho_pdf) as doc:
        texto_total = "\n".join(p.get_text("text") for p in doc)

    texto_total = limpar_numero_recibo(texto_total)
    match = re.search(r"([A-F0-9]{2}(?:\.[A-F0-9]{2}){8,80}-\d+)", texto_total)
    if match:
        return match.group(1)

    return ""


def extrair_dados_pdf(caminho_pdf: Path) -> dict:
    return {
        "periodo de apuração": extrair_periodo_apuracao(caminho_pdf),
        "data/hora recebimento": extrair_data_hora_recebimento(caminho_pdf),
        "número do recibo": extrair_numero_recibo(caminho_pdf),
    }


def carregar_abas_match(caminho_match: str):
    df_encontrados = pd.read_excel(caminho_match, sheet_name=ABA_ENCONTRADOS)
    df_revisar = pd.read_excel(caminho_match, sheet_name=ABA_REVISAR)
    return df_encontrados, df_revisar


def montar_lista_clientes_processar(df_encontrados: pd.DataFrame, df_revisar: pd.DataFrame) -> list[dict]:
    clientes_processar = []

    for _, row in df_encontrados.iterrows():
        cliente = str(row.get(COLUNA_CLIENTE, "")).strip()
        pasta = str(row.get(COLUNA_PASTA, "")).strip()

        if cliente and pasta and pasta.lower() != "nan":
            clientes_processar.append({
                "cliente": cliente,
                "pasta_cliente": pasta,
                "origem_match": "Encontrados"
            })

    for _, row in df_revisar.iterrows():
        cliente = str(row.get(COLUNA_CLIENTE, "")).strip()
        pasta = str(row.get(COLUNA_PASTA, "")).strip()

        if not cliente or not pasta or pasta.lower() == "nan":
            continue

        confirmado = criar_popup_confirmacao(cliente, pasta)

        if confirmado:
            clientes_processar.append({
                "cliente": cliente,
                "pasta_cliente": pasta,
                "origem_match": "Revisar_Manual"
            })

    return clientes_processar


def adicionar_log(logs: list, cliente: str, tipo_obrigacao: str, local: str, mensagem: str):
    logs.append({
        "cliente": cliente,
        "tipo da obrigação": tipo_obrigacao,
        "local": local,
        "mensagem": mensagem
    })


def adicionar_resultado(resultados: list, mes_ano: str, tipo_obrigacao: str, arquivo_idx: int, dados_pdf: dict):
    resultados.append({
        "mês.ano": mes_ano,
        "tipo da obrigação": tipo_obrigacao,
        "arquivo": arquivo_idx,
        "período de apuração": dados_pdf.get("periodo de apuração", ""),
        "data/hora recebimento": dados_pdf.get("data/hora recebimento", ""),
        "número do recibo": dados_pdf.get("número do recibo", ""),
    })


def localizar_pasta_obrigacao(pasta_cliente: str, tipo_obrigacao: str):
    base_obrigacoes = Path(pasta_cliente, *CAMINHO_FIXO_ATE_OBRIGACOES)

    if not base_obrigacoes.exists() or not base_obrigacoes.is_dir():
        return None

    candidatos_normalizados = {
        normalizar_texto_comparacao(nome)
        for nome in NOMES_PASTA_OBRIGACOES.get(tipo_obrigacao, [])
    }

    for subpasta in listar_subpastas(base_obrigacoes):
        nome_subpasta_norm = normalizar_texto_comparacao(subpasta.name)
        if nome_subpasta_norm in candidatos_normalizados:
            return subpasta

    return None


def localizar_subpasta_mes_ano_recursiva(pasta_inicial: Path, anos_desejados: list[str], profundidade_max: int = 3) -> list[Path]:
    encontrados = []

    def _buscar(pasta_atual: Path, profundidade: int):
        if profundidade > profundidade_max:
            return

        for subpasta in listar_subpastas(pasta_atual):
            nome = subpasta.name.strip()

            if mes_ano_pertence_aos_anos(nome, anos_desejados):
                encontrados.append(subpasta)

            _buscar(subpasta, profundidade + 1)

    _buscar(pasta_inicial, 0)
    return encontrados


def obter_pastas_mes(base_obrigacao: Path, cliente: str, tipo_obrigacao: str, logs: list, anos_desejados: list[str]) -> list[Path]:
    pastas_mes = []

    if not base_obrigacao.exists():
        return pastas_mes

    subpastas_raiz = listar_subpastas(base_obrigacao)

    if not subpastas_raiz:
        adicionar_log(
            logs,
            cliente,
            tipo_obrigacao,
            str(base_obrigacao),
            "Nenhuma subpasta encontrada dentro da obrigação."
        )
        return pastas_mes

    encontrou_alguma_pasta_ano = False
    encontrou_alguma_pasta_mes_direta = False

    for subpasta in subpastas_raiz:
        nome = subpasta.name.strip()

        if mes_ano_pertence_aos_anos(nome, anos_desejados):
            encontrou_alguma_pasta_mes_direta = True
            pastas_mes.append(subpasta)

            subpastas_internas = localizar_subpasta_mes_ano_recursiva(subpasta, anos_desejados, profundidade_max=2)
            for sub in subpastas_internas:
                if sub not in pastas_mes:
                    pastas_mes.append(sub)
            continue

        if re.fullmatch(r"\d{4}", nome):
            if nome not in anos_desejados:
                continue

            encontrou_alguma_pasta_ano = True

            meses_diretos = listar_subpastas(subpasta)
            if not meses_diretos:
                adicionar_log(
                    logs,
                    cliente,
                    tipo_obrigacao,
                    str(subpasta),
                    "Nenhuma pasta de mês encontrada dentro do ano."
                )
                continue

            encontrou_mes_valido_no_ano = False

            for pasta_mes in meses_diretos:
                if mes_ano_pertence_aos_anos(pasta_mes.name, anos_desejados):
                    encontrou_mes_valido_no_ano = True
                    pastas_mes.append(pasta_mes)

                    subpastas_internas = localizar_subpasta_mes_ano_recursiva(pasta_mes, anos_desejados, profundidade_max=2)
                    for sub in subpastas_internas:
                        if sub not in pastas_mes:
                            pastas_mes.append(sub)
                else:
                    subpastas_recursivas = localizar_subpasta_mes_ano_recursiva(pasta_mes, anos_desejados, profundidade_max=2)
                    if subpastas_recursivas:
                        encontrou_mes_valido_no_ano = True
                        for sub in subpastas_recursivas:
                            if sub not in pastas_mes:
                                pastas_mes.append(sub)

            if not encontrou_mes_valido_no_ano:
                adicionar_log(
                    logs,
                    cliente,
                    tipo_obrigacao,
                    str(subpasta),
                    f"Nenhuma pasta de mês válida dos anos {', '.join(anos_desejados)} foi encontrada dentro do ano."
                )

    if not pastas_mes:
        if encontrou_alguma_pasta_ano:
            adicionar_log(
                logs,
                cliente,
                tipo_obrigacao,
                str(base_obrigacao),
                f"Foram encontradas pastas de ano, mas nenhuma pasta de mês válida dos anos {', '.join(anos_desejados)}."
            )
        elif not encontrou_alguma_pasta_mes_direta:
            adicionar_log(
                logs,
                cliente,
                tipo_obrigacao,
                str(base_obrigacao),
                f"Não foram encontradas pastas de ano nem pastas diretas no formato mês.ano para os anos {', '.join(anos_desejados)}."
            )

    vistos = set()
    pastas_unicas = []
    for pasta in sorted(pastas_mes, key=lambda p: str(p)):
        chave = str(pasta).lower()
        if chave not in vistos:
            vistos.add(chave)
            pastas_unicas.append(pasta)

    return pastas_unicas


def localizar_pasta_com_recibo(pasta_mes: Path, profundidade_max: int = 2) -> list[Path]:
    candidatas = []

    def _buscar(pasta_atual: Path, profundidade: int):
        if profundidade > profundidade_max:
            return

        pdfs = listar_pdfs_recibo(pasta_atual)
        if pdfs:
            candidatas.append(pasta_atual)

        for subpasta in listar_subpastas(pasta_atual):
            _buscar(subpasta, profundidade + 1)

    _buscar(pasta_mes, 0)

    vistos = set()
    unicas = []
    for pasta in candidatas:
        chave = str(pasta).lower()
        if chave not in vistos:
            vistos.add(chave)
            unicas.append(pasta)

    return unicas


def processar_obrigacao(
    cliente: str,
    pasta_cliente: str,
    tipo_obrigacao: str,
    resultados: list,
    logs: list,
    anos_desejados: list[str]
):
    base_obrigacao = localizar_pasta_obrigacao(pasta_cliente, tipo_obrigacao)

    if base_obrigacao is None:
        nomes_aceitos = " | ".join(NOMES_PASTA_OBRIGACOES.get(tipo_obrigacao, []))
        local_base = str(Path(pasta_cliente, *CAMINHO_FIXO_ATE_OBRIGACOES))
        adicionar_log(
            logs,
            cliente,
            tipo_obrigacao,
            local_base,
            f"Pasta da obrigação não encontrada. Nomes aceitos: {nomes_aceitos}"
        )
        return

    pastas_mes = obter_pastas_mes(base_obrigacao, cliente, tipo_obrigacao, logs, anos_desejados)

    if not pastas_mes:
        adicionar_log(
            logs,
            cliente,
            tipo_obrigacao,
            str(base_obrigacao),
            f"Nenhuma pasta de mês utilizável foi encontrada para os anos {', '.join(anos_desejados)}."
        )
        return

    encontrou_algum_pdf = False

    for pasta_mes in pastas_mes:
        mes_ano = pasta_mes.name
        pastas_com_recibo = localizar_pasta_com_recibo(pasta_mes, profundidade_max=2)

        if not pastas_com_recibo:
            adicionar_log(
                logs,
                cliente,
                tipo_obrigacao,
                str(pasta_mes),
                "Nenhum arquivo PDF com 'recibo' no nome foi encontrado nesta pasta nem em subpastas próximas."
            )
            continue

        for pasta_pdf in pastas_com_recibo:
            pdfs_recibo = listar_pdfs_recibo(pasta_pdf)

            if not pdfs_recibo:
                continue

            encontrou_algum_pdf = True

            for idx, pdf_path in enumerate(pdfs_recibo, start=1):
                try:
                    dados_pdf = extrair_dados_pdf(pdf_path)

                    if not dados_pdf["periodo de apuração"]:
                        adicionar_log(
                            logs,
                            cliente,
                            tipo_obrigacao,
                            str(pdf_path),
                            "Período de apuração não encontrado no PDF."
                        )

                    if not dados_pdf["data/hora recebimento"]:
                        adicionar_log(
                            logs,
                            cliente,
                            tipo_obrigacao,
                            str(pdf_path),
                            "Data/hora de recebimento não encontrada no PDF."
                        )

                    if not dados_pdf["número do recibo"]:
                        adicionar_log(
                            logs,
                            cliente,
                            tipo_obrigacao,
                            str(pdf_path),
                            "Número do recibo não encontrado no PDF."
                        )

                    adicionar_resultado(
                        resultados,
                        mes_ano=mes_ano,
                        tipo_obrigacao=tipo_obrigacao,
                        arquivo_idx=idx,
                        dados_pdf=dados_pdf
                    )

                except Exception as e:
                    adicionar_log(
                        logs,
                        cliente,
                        tipo_obrigacao,
                        str(pdf_path),
                        f"Erro ao processar PDF: {e}"
                    )

    if not encontrou_algum_pdf:
        adicionar_log(
            logs,
            cliente,
            tipo_obrigacao,
            str(base_obrigacao),
            f"Nenhum PDF de recibo foi encontrado em nenhuma pasta da obrigação para os anos {', '.join(anos_desejados)}."
        )


def exportar_excel_cliente(cliente: str, resultados: list, logs: list, pasta_saida: Path):
    nome_arquivo = sanitizar_nome_arquivo(cliente)
    caminho_saida = pasta_saida / f"{nome_arquivo}.xlsx"

    colunas_resultados = [
        "mês.ano",
        "tipo da obrigação",
        "arquivo",
        "período de apuração",
        "data/hora recebimento",
        "número do recibo",
    ]

    colunas_logs = [
        "cliente",
        "tipo da obrigação",
        "local",
        "mensagem",
    ]

    df_resultados = pd.DataFrame(resultados, columns=colunas_resultados)
    df_logs = pd.DataFrame(logs, columns=colunas_logs)

    with pd.ExcelWriter(caminho_saida, engine="openpyxl") as writer:
        df_resultados.to_excel(writer, sheet_name=NOME_ABA_RESULTADOS, index=False)
        df_logs.to_excel(writer, sheet_name=NOME_ABA_LOGS, index=False)

    return caminho_saida


def processar_cliente_recibos(item_cliente: dict, pasta_saida: Path, anos_desejados: list[str]):
    cliente = item_cliente["cliente"]
    nome_pasta_cliente = item_cliente["pasta_cliente"]
    pasta_cliente = Path(CLIENTES_DIR) / nome_pasta_cliente

    resultados = []
    logs = []

    log(f"Cliente: {cliente}")
    log(f"Pasta no match: {nome_pasta_cliente}")
    log(f"Caminho montado: {pasta_cliente}")
    log(f"Existe? {pasta_cliente.exists()}")

    if not pasta_cliente.exists():
        adicionar_log(
            logs,
            cliente,
            "",
            str(pasta_cliente),
            "A pasta do cliente vinda do arquivo de match não existe."
        )
        return exportar_excel_cliente(cliente, resultados, logs, pasta_saida)

    processar_obrigacao(
        cliente=cliente,
        pasta_cliente=str(pasta_cliente),
        tipo_obrigacao="efd",
        resultados=resultados,
        logs=logs,
        anos_desejados=anos_desejados
    )

    processar_obrigacao(
        cliente=cliente,
        pasta_cliente=str(pasta_cliente),
        tipo_obrigacao="sped",
        resultados=resultados,
        logs=logs,
        anos_desejados=anos_desejados
    )

    return exportar_excel_cliente(cliente, resultados, logs, pasta_saida)


# =========================
# MAIN
# =========================
def main():
    global UI
    UI = ProgressUI()

    try:
        set_status("Aguardando seleção de arquivos...")
        log("Selecione os caminhos necessários para iniciar o processo.")

        arquivo_excel = selecionar_arquivo_consulta()
        pasta_match = selecionar_pasta_salvar_match()
        pasta_base_resultados = selecionar_pasta_resultados()
        anos_desejados = selecionar_anos_consulta()

        arquivo_match = str(Path(pasta_match) / NOME_ARQUIVO_MATCH)
        pasta_saida = obter_pasta_saida_resultados(pasta_base_resultados)

        log(f"Planilha de consulta selecionada: {arquivo_excel}")
        log(f"Pasta para salvar o match: {pasta_match}")
        log(f"Pasta base de resultados: {pasta_base_resultados}")
        log(f"Pasta final de resultados: {pasta_saida}")
        log(f"Anos selecionados: {', '.join(anos_desejados)}")

        set_status("Gerando arquivo de match...")
        caminho_match = gerar_arquivo_match(arquivo_excel, arquivo_match)

        set_status("Lendo match gerado...")
        log("Lendo match gerado e processando recibos...")

        df_encontrados, df_revisar = carregar_abas_match(caminho_match)
        clientes_processar = montar_lista_clientes_processar(df_encontrados, df_revisar)

        if MODO_TESTE:
            clientes_processar = clientes_processar[:LIMITE_TESTE]

        total_clientes = len(clientes_processar)
        log(f"Total de clientes aprovados para processamento: {total_clientes}")

        for i, item_cliente in enumerate(clientes_processar, start=1):
            cliente = item_cliente["cliente"]
            origem = item_cliente["origem_match"]

            set_status(f"Processando cliente {i} de {total_clientes}")
            set_progress(i, total_clientes)

            log("")
            log(f"Processando cliente: {cliente} | origem: {origem}")

            try:
                caminho_saida = processar_cliente_recibos(item_cliente, pasta_saida, anos_desejados)
                log(f"Arquivo gerado: {caminho_saida}")
            except Exception as e:
                log(f"Erro geral ao processar cliente {cliente}: {e}")

        set_progress(total_clientes, total_clientes)
        UI.finalizar("Processo concluído com sucesso.")

    except SystemExit as e:
        if UI is not None:
            UI.finalizar(str(e))
        else:
            raise
    except Exception as e:
        if UI is not None:
            UI.finalizar(f"Erro inesperado: {e}")
        else:
            raise

    UI.root.mainloop()


if __name__ == "__main__":
    main()