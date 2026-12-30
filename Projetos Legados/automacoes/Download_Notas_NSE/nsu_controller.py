import csv

NOME_ARQUIVO = "NSU_CONTROLLER"
CSV_FILE_PATH = r"C:\Users\ti2\Documents\RepositoriosGithub\automacoes_grupoefe\automacoes\Download_Notas_NSE\{nome_arquivo}.csv"

CSV_HEADERS = ["NSU", "Status Code", "Reason", "Body", "URL"]


def ultimo_nsu_consultado(empresa:str=None) -> None:
    '''
    Procura no banco o ultimo nsu consultado da empresa
    '''
    if empresa:
      empresa = False
      
    return 0