from selenium.webdriver.chrome.options import Options
from dotenv import load_dotenv
import os

#======================================AREA DE SET DE TESTES======================================

PATH_DOTENV = r'C:\Users\YsaakLupino\Documents\GitHub\automacoes_grupoefe\automacoes\RPA_Dashboard_Onvio\.env'
PATH_DESTINATION_FILE = r'C:\Users\YsaakLupino\Documents\GitHub\automacoes_grupoefe\automacoes\RPA_Dashboard_Onvio\Tests'


<<<<<<< Updated upstream
    RETURNS 
    '''
    global PATH_DESTINATION_FILE, PATH_DOTENV

    PATH_DOTENV = r'C:\Users\ti2\Documents\RepositoriosGithub\automacoes_grupoefe\automacoes\RPA_Dashboard_Onvio\.env'
    PATH_DESTINATION_FILE = r'C:\Users\ti2\Desktop'
ysaak()#Comentar essa linha para voltar as variaveis padrão
=======
>>>>>>> Stashed changes
#=======================================AREA DE SET DE TESTES=========================

load_dotenv(PATH_DOTENV)

credentials = {
               'email': os.getenv('EMAIL'),
               'password': os.getenv('PASSWORD'),
               'tenant_id': os.getenv('TENANT_ID'),
               'client_id': os.getenv('CLIENT_ID'),
               'client_secret': os.getenv('CLIENT_SECRET')
               }

endpoints = {
            'url': r"https://onvio.com.br/api/br-payroll-sr/v1/",
            'general_url': r"https://onvio.com.br/api/service-requesting/v1/tickets/generic",
            'destination': PATH_DESTINATION_FILE,
            'count': {
                "itemsPerPage": 1,
                "pageIndex": 1,
                "filter": '{"groups":[{"useOr":false,"items":[{"by":"firmStatus","op":"IN","value":"1,2,3,7,8"}]}]}',
            },
            'parameters': {
                            "itemsPerPage": 100,
                            "orderBy": "lastUpdated desc",
                            "assignedtome": "false",
                            "expand": "clientExpanded,staffResponsibleExpanded,requesterExpanded",
                            "filter": '{"groups":[{"useOr":false,"items":[{"by":"firmStatus","op":"IN","value":"1,2,3,6,7,8"}]}]}'
            },
            'employes': {
                'count': {
                    'itemsPerPage': 1,
                    'pageIndex': 1,
                    'filter': '{"groups":[{"useOr":false,"items":[{"by":"firmStatus","op":"IN","value":"1,2,4,7"}]}]}'
                },
                'parameters': {
                    "itemsPerPage": 100,
                    "filter": '{"groups":[{"useOr":false,"items":[{"by":"firmStatus","op":"IN","value":"1,2,4,7"}]}]}',
                    "orderBy": "lastUpdated desc",
                    "assignedtome": False,
                    "expand": "clientEmployeeExpanded,clientExpanded,staffResponsibleExpanded"
            }},
            'rubrics': {
                'count': {
                    'itemsPerPage': 1,
                    'pageIndex': 1,
                    'filter': '{"groups":[{"useOr":false,"items":[{"by":"firmStatus","op":"IN","value":"1,2,3,4,9"}]}]}'
                },
                'parameters': {
                    "itemsPerPage": 100,
                    "filter": '{"groups":[{"useOr":false,"items":[{"by":"firmStatus","op":"IN","value":"1,2,3,4,9"}]}]}',
                    "orderBy": "lastUpdated desc",
                    "assignedtome": False,
                    "expand": "clientEmployeeExpanded,clientExpanded,staffResponsibleExpanded"
            }}
            }

config_endpoints = [
    (None, 'SOLICITACOES_GERAIS.xlsx'),
    ('employees-registrations', 'CADASTRO_DE_EMPREGADOS.xlsx'),
    ('taxpayers-registrations', 'CADASTRO_DE_CONTRIBUINTES.xlsx'),
    ('interns-registrations', 'CADASTRO_DE_ESTAGIARIOS.xlsx'),
    ('prior-notice-vacations', 'AVISO_PREVIO_DE_FERIAS.xlsx'),
    ('vacation-calculations', 'CALCULO_DE_FERIAS.xlsx'),
    ('prior-notice-terminations', 'SOLICITACOES_DE_RESCISAO.xlsx'),
    ('termination-calculations', 'CALCULO_DE_RESCISAO.xlsx'),
    ('employee-leave', 'SOLICITACOES_DE_AFASTAMENTO_DE_EMPREGADO.xlsx'),
    ('payroll-entries', 'LANCAMENTO_DE_RUBRICAS_NA_FOLHA.xlsx')
]

sharepoint = r"https://graph.microsoft.com/v1.0/sites/gravitonsolucoescombr.sharepoint.com:/sites/EFE"
onvio = r"https://onvio.com.br/br-portal-do-cliente/service-requesting/general"

prefs = {
            "download.prompt_for_download": False,
            "download.directory_upgrade": True,
            "download.default_directory": endpoints['destination'],
            "profile.default_content_settings.popups": 0,
            "profile.default_content_setting_values.automatic_downloads": 1
        }

args = [
    "--headless=new", 
    "--window-size=1500,1080", 
    '--disable-gpu', 
    '--no-sandbox', 
    '--disable-dev-shm-usage'
    ]
