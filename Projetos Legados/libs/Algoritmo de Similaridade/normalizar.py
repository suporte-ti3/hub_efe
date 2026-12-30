import unicodedata
import re



PALAVRAS_IRRELEVANTES_PADRAO = {
    'LTDA', 'ME', 'EIRELI', 'SA', 'SS', 'EM', 'EPP', 'DE', 'EMPRESA', 'GRUPO', 'HOLDING',
    'INDUSTRIA', 'COMERCIO', 'SERVICOS', 'CONSORTE', 'CONSORCIO', 'SOLUCOES', 'CONSULTORIA',
    'DA', 'DO', 'DAS', 'DOS', 'ADMINISTRATIVO', 'ADMINISTRATIVOS', 'APOIO', 'ASSESSORIA', 'JUNDIAI',
    'ADMINISTRATIVA', 'ADMINISTRATIVAS', 'EXECUTIVO', 'SPE', 'TECNOLOGIA', 'TRANSPORTE', 'TRANSPORTES',
    'DESCARGA', 'CARGA', 'PARTICIPACOES', 'INSTITUTO', 'EMPREENDIMENTO', 'EMPREENDIMENTOS', 'INFORMATICA'
}

def normalizar_str(st:str) -> str:
    '''
    Normaliza strings:
        Remove acentos, deixa em maiscula, remove pontuações (?!@#)
        Remove espaços desncessários, remove palavras irrelevantes como LTDA ou S/A
    '''
    st = st.upper().strip()
    st = unicodedata.normalize('NFD',st)
    st = [c for c in st if unicodedata.category(c) != "Mn"]
    st = "".join(c for c in st)
    st = re.sub(r"[^A-Z0-9 ]", " ", st)
    st = re.sub(r"\s+", " ", st).strip()
    st = st.split()
    st = [word for word in st if not word.isdigit() and word not in PALAVRAS_IRRELEVANTES_PADRAO]
    st = " ".join(c for c in st)
    return st