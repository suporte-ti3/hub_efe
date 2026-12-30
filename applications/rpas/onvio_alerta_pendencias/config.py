from selenium.webdriver.chrome.options import Options

url = r"https://onvio.com.br/br-portal-do-cliente/service-requesting/general"
destination = r"Downloads"

# Definição de parâmetros da instância do Navegador em segundo plano
options = Options()
prefs = {
            "download.prompt_for_download": False,
            "download.directory_upgrade": True,
            "download.default_directory": destination,
            "profile.default_content_settings.popups": 0,
            "profile.default_content_setting_values.automatic_downloads": 1
        }
options.add_experimental_option("prefs", prefs)
options.add_argument("--headless=new")
options.add_argument("--window-size=1500,1080")
options.add_argument("--disable-gpu")
options.add_argument("--no-sandbox")
options.add_argument("--disable-dev-shm-usage")

api = r"https://onvio.com.br/api/service-requesting/v1/tickets/generic"

departments = [
    "B1699B3E04D94BAFBD3DF2965E105461", #Certidão Negativa de Débito
    "0F8BABD229784845AA4B8EFD38F5204D", #Contabilidade
    "73FAF2C3C1A84D88B3B8F2F07FF16595", #Financeiro
    "957E3C02B55A489581E27E56A70E2CCF", #Tributário
    "93FBDF8BECB24922B1F4BD742DF74898", #Legalização
    "5660AB40A42245528B49283F14446009", #Trabalhista
    "22EF98F089D34941A7FD4C15B9E02483", #Comercial
    "042C99BF46014E0C817F229E05375697", #Obsoleto_Legalização
    "4E56D7CFF19A42E1B883F987ABF09E95", #Obsoleto_Patrimônio
]
dep_names = [
    "Certidão Negativa de Débito",
    "Contabilidade",
    "Financeiro",
    "Tributário",
    "Legalização",
    "Trablhista",
    "Comercial",
    "Obsoleto_Legalização",
    "Obsoleto_Patrimônio"
]