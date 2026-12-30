import os
import sys
from pathlib import Path

VERSION = "2.0.0"
RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
CLIENTS_FILE = Path(os.environ.get("ONVIO_CLIENTS_FILE", r"Z:\Comum\TI\Automações - Auxiliares\Pastas Clientes\Clientes_Ativos.xlsx"))
DISTRIBUTION = Path(os.environ.get("ONVIO_DISTRIBUTION", r"Z:\Comum\TI\Desenvolvimento\RPAs em código\Onvio\RPA_Solicitacoes_Gerais"))

DEPARTMENTS = {
    "Administrativo": "8922728DD2DC465EA0F6DC000F6D5EBD",
    "Certidão Negativa de Débito": "B1699B3E04D94BAFBD3DF2965E105461",
    "Contabilidade": "0F8BABD229784845AA4B8EFD38F5204D",
    "Fiscal_Tributário": "957E3C02B55A489581E27E56A70E2CCF",
    "Legalização_Societário": "93FBDF8BECB24922B1F4BD742DF74898",
    "Pessoal_Trabalhista": "5660AB40A42245528B49283F14446009",
    "Sucesso do Cliente + Financeiro EFE": "22EF98F089D34941A7FD4C15B9E02483",
    "BPO Financeiro": "73FAF2C3C1A84D88B3B8F2F07FF16595",
}


