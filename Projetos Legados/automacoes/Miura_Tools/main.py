import pypdf
import re

CAMINHO_PDF = "PDF_teste.pdf"
PASTA_SAIDA = r"C:\Users\ti2\Documents\RepositoriosGithub\automacoes_grupoefe\automacoes\Miura_PDFSplit\Teste"

REGEX_MESES = r"Janeiro|Fevereiro|Mar[cç]o|Abril|Maio|Junho|Julho|Agosto|Setembro|Outubro|Novembro|Dezembro|0[1-9]|1[0-2]"

REGEX_NOME = r"(?is)(?:Matr[ií]cula\s*:\s*\d+\s+Nome\s*:|Nome\s*:)\s*(.*?)(?:\s+Local\s*:|\s*\n\s*Matr[ií]cula\s*:)"

REGEX_DATA = rf"(?is)(?:C\s*Custo\s*:\s*.*?\b|.*\b\d{{2}}/(?=(?:{REGEX_MESES})/\d{{4}}\b(?=.*?Totais:)))({REGEX_MESES})/(\d{{4}})\b"

def ler_pdf(caminho_pdf):
    pdf_reader = pypdf.PdfReader(caminho_pdf)
    return pdf_reader

def criar_lista_paginas(pdf: pypdf.PdfReader):
    return [pypdf.PdfWriter().add_page(pagina) for pagina in pdf.pages]

def criar_dict_infos(lista_pdfs_funcionarios):
    dict_infos_funcionarios = {}

    for numero_pagina, pdf_funcionario in enumerate(lista_pdfs_funcionarios, start=1):
        texto = pdf_funcionario.extract_text() or ""

        Nome = re.findall(REGEX_NOME, texto)
        competencia = re.findall(REGEX_DATA, texto)
        pagina = pdf_funcionario

        if not Nome:
            raise ValueError(f"Nome não encontrado na página {numero_pagina}")

        if not competencia:
            raise ValueError(f"Competência não encontrada na página {numero_pagina}")

        dict_infos_funcionarios[Nome[0].strip().upper()] = {
            "Pagina": pagina,
            "Competencia": competencia[0]
        }

    return dict_infos_funcionarios

def salvar_pdfs(dict_infos_funcionarios):
    for nome, info in dict_infos_funcionarios.items():
        pagina = info["Pagina"]
        competencia = f"{info['Competencia'][0]}.{info['Competencia'][1]}"
        nome_arquivo = f"{nome}_{competencia}.pdf"
        if PASTA_SAIDA:
            nome_arquivo = f"{PASTA_SAIDA}/{nome_arquivo}"
        pdf_writer = pypdf.PdfWriter()
        pdf_writer.add_page(pagina)
        with open(nome_arquivo, "wb") as output_pdf:
            pdf_writer.write(output_pdf)
