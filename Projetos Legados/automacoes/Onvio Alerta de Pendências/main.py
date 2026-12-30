import chrome
import config
from dotenv import load_dotenv
import os
import requests
from datetime import datetime
from microsoft_apps import MakePowerAutomate
import sys

# Definição de variáveis configuradas
url = config.url
destination = config.destination
options = config.options
api = config.api
departments = config.departments

# Definição do dia de execução FqRjA!l$T0h
day = datetime.now().weekday()
if day == 5 or day == 6:
    sys.exit()

# Recuperação de variáveis credenciais
load_dotenv(r'C:\Documentos\EFE\aplicativos_efe\Concluídos\Rotinas Automáticas\Alerta de pendências\credentials.env')
email = os.getenv('ONVIO_EMAIL')
password = os.getenv('ONVIO_PASSWORD')
PowerAutomate_url = os.getenv("URL")
flow = MakePowerAutomate(url=PowerAutomate_url)

# Recuperação de token para chamada de APIs do Onvio
token = f'UDSLongToken {chrome.complete_login(url, destination, options, email, password)}'
headers = {"Authorization": token}

def make_post(department, value):
        payload = {"group": department,
                   "mensagem": f"Atenção, temos no momento {value} Onvios pendentes no departamento {department}."}
        flow.run_powerautomate_flow(payload)

for d in departments:
    pars = {
        "itemsPerPage": 100,
        "pageIndex": 1,
        "startIndex": 0,
        "filter": f'{{"groups":[{{"useOr":false,"items":[{{"by":"departmentId","op":"EQ","value":"{d}"}}, {{"by":"firmStatus","op":"IN","value":"1,2,3,7,8"}}]}}]}}',
        "orderBy": "lastUpdated desc",
        "assignedtome": "false",
        "expand": "clientExpanded,staffResponsibleExpanded,requesterExpanded"
    }

    response = requests.get(api, params=pars, headers=headers)
    data = response.json()
    try:
        total = int(data.get('totalItems', 0))
    except:
        total = None
    
    if total is not None and isinstance(total, int):
        match d:
            case "B1699B3E04D94BAFBD3DF2965E105461":
                department = "Certidão Negativa de Débito"
                make_post(department, total)
            case "0F8BABD229784845AA4B8EFD38F5204D":
                department = "Contabilidade"
                make_post(department, total)
            case "73FAF2C3C1A84D88B3B8F2F07FF16595":
                department = 'Financeiro'
                make_post(department, total)
            case "957E3C02B55A489581E27E56A70E2CCF":
                department = "Tributário"
                make_post(department, total)
            case "93FBDF8BECB24922B1F4BD742DF74898":
                department = "Legalização"
                make_post(department, total)
            case "5660AB40A42245528B49283F14446009":
                department = "Trabalhista"
                make_post(department, total)
            case "22EF98F089D34941A7FD4C15B9E02483":
                department = "Comercial"
                make_post(department, total)
            case "042C99BF46014E0C817F229E05375697":
                department = "Legalização Obsoleto"
                make_post(department, total)
            case "4E56D7CFF19A42E1B883F987ABF09E95":
                department = 'Obsoleto Patrimônio'
                make_post(department, total)