import config
from Browser_Manager.chrome_ import Chrome_Manager
from Browser_Manager.Tools.Onvio import login, requesters
from sharepoint import Sharepoint
import df_clear as clear
import os
from judge import Judge
from models import colums

# Carregamento de variáveis
credentials = config.credentials
endpoints = config.endpoints
configurations = config.config_endpoints
sharepoint = config.sharepoint
onvio_url = config.onvio
prefs = config.prefs
args = config.args


# Configuração do navegador
print('Obtendo token do Onvio...')
chrome = Chrome_Manager(
                        arg_options = args,
                        prefs = prefs,
                        url = onvio_url,
                        destination = endpoints['destination'],
                        waiting = 60
                    )
# Configuração do Onvio e recuperação do Token de acesso
onvio = login.Onvio(
              user_email = credentials['email'],
              user_password = credentials['password'],
              browser = chrome
              )
token = onvio.login()

# Iniciação do cliente de requisições
client = requesters.OnvioRequests(token)

# Criação dos arquivos
print('Criando os dataframes...')
for sufix, file in configurations:
    if sufix is None:
        # Solicitações Gerais
        url = endpoints['general_url']
        count = endpoints['count']
        params = endpoints['parameters']
    elif sufix in ('employees-registrations', 'taxpayers-registrations', 'interns-registrations'):
        # Cadastros
        url = endpoints['url'] + sufix
        count = endpoints['employes']['count']
        params = endpoints['employes']['parameters']
    elif sufix == 'payroll-entries':
        # Rúbricas
        url = endpoints['url'] + sufix
        count = endpoints['rubrics']['count']
        params = endpoints['rubrics']['parameters']
    else:
        # Demais endpoints
        url = endpoints['url'] + sufix
        count = endpoints['count']
        params = endpoints['parameters']

    # Criação do arquivo Excel
    excel_path = fr'{endpoints['destination']}\{file}'
    df = client.dataframe_json(params_count=count, params=params, base_url=url)

        
    df = clear.extract_names_from_expanded(df)
    Judge(df,sufix,colums).judge()
    df.to_excel(excel_path, index=False)

print("Atualizando o diretório do Sharepoint...")

# Instancia o SharePoint
sharepoint = Sharepoint(
    tenant_id=credentials['tenant_id'],
    client_id=credentials['client_id'],
    client_secret=credentials['client_secret'],
    site=config.sharepoint
)

# Criar lista apenas dos arquivos que existem na pasta
existing_files = []
for file_name in [name for _, name in config.config_endpoints]:
    file_path = fr"{endpoints['destination']}\{file_name}"
    if os.path.exists(file_path):
        existing_files.append(file_name)
    else:
        print(f"Arquivo não encontrado (será ignorado): {file_name}")

# Sincronizar apenas os existentes
sharepoint.sync_folder(
    local_folder=endpoints['destination'],
    file_list=existing_files,
    folder_name='Onvio'
)

# Deleta apenas os arquivos que estão na lista de endpoints
clear.del_local_files(
    endpoints['destination'],
    [name for _, name in config.config_endpoints]
)
clear.del_local_files(endpoints['destination'], ['downloads.htm'])