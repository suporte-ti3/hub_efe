
from tkinter import filedialog
import os

DIR_XLSX_CLIENTES = ""
DIR_CLIENTES_REDE =r"Z:\Comum\Clientes"
ARRAY_CLIENTES_REDE = []
DIR_RESPONSE_XLSX = ""

def get_dir_xlsx_clientes():
    global DIR_XLSX_CLIENTES
    DIR_XLSX_CLIENTES = filedialog.askopenfilename(title="Selecione a planilha de cliente lucro real e presumido", filetypes=[("Arquivos Excel", "*.xlsx;*.xls")])
    print(f"Caminho da planilha selecionada: {DIR_XLSX_CLIENTES}")

def get_pastas_clientes_de_rede():
    if os.path.exists(DIR_CLIENTES_REDE):
        global ARRAY_CLIENTES_REDE
        ARRAY_CLIENTES_REDE = [cliente for cliente in os.listdir(DIR_CLIENTES_REDE) if os.path.isdir(os.path.join(DIR_CLIENTES_REDE, cliente))]
    else:
        print(f"O diretório {DIR_CLIENTES_REDE} não foi encontrado.")

def get_dir_response_xlsx():
    global DIR_RESPONSE_XLSX
    DIR_RESPONSE_XLSX = filedialog.askdirectory(title="Selecione o diretório para salvar a planilha de resposta")
    print(f"Caminho do diretório selecionado: {DIR_RESPONSE_XLSX}")

