
from pathlib import Path

# ==========================================
# CONFIGURAÇÕES DA APLICAÇÃO
# ==========================================

APP_NAME = "LoteFacil EFE"

# Dimensões fixas da janela
WINDOW_WIDTH = 400
WINDOW_HEIGHT = 500

# Diretório padrão do usuário
USER_HOME = Path.home()

# ==========================================
# IDENTIDADE VISUAL
# ==========================================

COLORS = {
    "background": "#090B10",
    "frame": "#14171F",
    "label": "#1B1F29",
    "button": "#1B1F29",
    "processing": "#7F1D1D",
    "scrollbar": "#7F1D1D",
    "information": "#BF2422",
    "border": "#2A2F3A",
    "title": "#F8FAFC",
    "text": "#9CA3AF",
}

# ==========================================
# CONFIGURAÇÕES DE PROCESSAMENTO
# ==========================================

# Quantidade de arquivos analisados por lote
SCAN_BATCH_SIZE = 500

# Extensões utilizadas quando um arquivo não possui extensão
DEFAULT_EXTENSION = "SEM_EXTENSAO"

# Nome inicial das pastas numeradas
DEFAULT_FOLDER_NAME = "Arquivos"

# Unidades de tamanho
SIZE_UNITS = {
    "MB": 1024 ** 2,
    "GB": 1024 ** 3,
}

# ==========================================
# ESTRATÉGIAS DE SEPARAÇÃO
# ==========================================

SEPARATION_RULES = {
    "Tamanho": "size",
    "Quantidade": "quantity",
    "Data de criação": "date",
    "Extensão": "extension",
    "Ordem alfabética": "alphabetical",
}