from selenium import webdriver
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.common.exceptions import TimeoutException
import os

downloads = downloads_path = os.path.expanduser("~/Downloads")

class Chrome_Manager:
    def __init__(self, arg_options=None, prefs=None, url=None, destination=downloads, waiting=30):
        if not url:
            raise ValueError("URL obrigatória!")
        self.arg_options = arg_options if arg_options else []
        self.prefs = prefs
        self.url = url
        self.waiting = waiting
        self.destination = os.path.abspath(
            os.path.expanduser(destination or downloads)
        )
        os.makedirs(self.destination, exist_ok=True)
        self.driver, self.wait = self.start_chrome()

    def config_options(self):
        """
        config_options
        ==============
        **Descrição:** Cria um objeto de opções do Chrome com as opções e preferências atribuídas na chamada.\n
        **Parâmetros:** Lista de opções, Dicionário de Preferências\n
        **Retornos:** Objeto de opções para a instância do navegador.\n

        **Exemplos de argumentos:**\n
        '--window-size=1500,1080'\n
        '--disable-gpu'\n
        '--no-sandbox'\n
        '--disable-dev-shm-usage'\n
        '--headless=new'\n

        **Exemplos de preferências:**\n
        "download.prompt_for_download": False\n
        "download.directory_upgrade": True\n
        "download.default_directory": diretório\n
        "profile.default_content_settings.popups": 0\n
        "profile.default_content_setting_values.automatic_downloads": 1
        """
        options = ChromeOptions()
        if self.prefs is not None:
            options.add_experimental_option('prefs', self.prefs)
        if self.arg_options is not None and isinstance(self.arg_options, list):
            for i in self.arg_options:
                options.add_argument(i)

        return options

    def start_chrome(self):
        """
        start_chrome
        ===========
        **Desrição:** Abre uma instância do chrome e retorna o driver e o tempo de espera de elementos\n
        **Parâmetros:** URL, browser_options(Chrome)\n
        **Retornos:** driver, wait
        """

        self.options = self.config_options()
        try:
            driver = webdriver.Chrome(options=self.options)
        except Exception as e:
            raise RuntimeError(
                "Não foi possível iniciar uma instância do Chrome. "
                "Verifique se o Google Chrome está instalado.\n"
                "Instalador: https://www.google.com/chrome/\n"
                f"Erro original: {e}"
            ) from e

        if '--headless=new' in self.arg_options:
            driver.execute_cdp_cmd(
                "Page.setDownloadBehavior",
                {"behavior": "allow", "downloadPath": self.destination}
            )

        driver.get(self.url)
        wait = WebDriverWait(driver, self.waiting)
        return driver, wait

    def locate_cookie(self, name, timeout=10):
        '''
        get_cookies_string
        ======
        **Descrição:** Aguarda um cookie específico aparecer.\n
        **Parâmetros:** Nome do cookie, tempo máximo de espera.\n
        **Retornos:** Bool
        '''
        try:
            WebDriverWait(self.driver, timeout).until(
                lambda d: any(c['name'] == name for c in d.get_cookies())
            )
            return True
        except:
            return False

    def get_cookie_value(self, name):
        """
        get_cookie_value
        =================
        **Descrição:** Retorna o valor de um cookie específico.\n
        **Parâmetros:** Nome do cookie.\n
        **Retornos:** Valor do cookie ou None
        """
        cookies = self.driver.get_cookies()
        for cookie in cookies:
            if cookie['name'] == name:
                return cookie['value']
        return None

    def button_click(self, xpath):
        '''
        button_click
        ======
        **Descrição:** Clica em um elemento da página web apartir do código xpath correspondente.\n
        **Parâmetros:** Código do elemento xpath, tempo de espera do carremaento do elemento.\n
        **Retornos:** Null
        '''
        btn = self.wait.until(
            EC.element_to_be_clickable((By.XPATH, f'{xpath}'))
        )
        btn.click()

    def await_element(self, xpath, condition="visible", timeout=None):
        conditions = {
            "present": EC.presence_of_element_located,
            "visible": EC.visibility_of_element_located,
            "clickable": EC.element_to_be_clickable
        }

        if condition not in conditions:
            raise ValueError(f"Condição inválida: {condition}")

        wait = WebDriverWait(self.driver, timeout or self.waiting)

        try:
            wait.until(conditions[condition]((By.XPATH, xpath)))
            return True
        except TimeoutException:
            return False

    def get_entry(self, xpath, text):
        '''
        get entry
        ======
        **Descrição:** Envia um texto para uma entrada de dados manual na web.\n
        **Parâmetros:** Texto a ser enviado, Código do elemento xpath, tempo de espera do carremaento do elemento.\n
        **Retornos: Null
        '''
        element = self.wait.until(
            EC.visibility_of_element_located((By.XPATH, f'{xpath}'))
        )
        if element:
            element.send_keys(text)
        else:
            print('Elemento não localizado!')

    def send_key(self, xpath):
        # Por enquanto só envia Enter
        element = self.wait.until(
            EC.visibility_of_element_located((By.XPATH, f'{xpath}'))
        )
        if element:
            element.send_keys(Keys.ENTER)
        else:
            print('Elemento não localizado!')

    def close(self):
        '''
        close
        ======
        **Descrição:** Fecha a instância do navegador.
        '''
        if self.driver:
            self.driver.quit()

    def screenshot(self, filename="sel_screenshot.png"):
        '''
        screenshot
        ======
        **Descrição:** Tira print da página web.\n
        **Parâmetros:** Nome do arquivo da imagem.
        '''
        self.driver.save_screenshot(filename)

    def switch_tab(self, index=None, title=None, url_contains=None):
        '''
        switch_tab
        ======
        **Descrição:** Alterna entre abas da instância do navegador por índice, título ou url.\n
        **Parâmetros: endereço [0, 1, 2...], título da aba, url da aba\n
        **Retornos:** True ou False'''

        handles = self.driver.window_handles

        def switch_by_index(idx):
            if 0 <= idx < len(handles):
                self.driver.switch_to.window(handles[idx])
                return True
            else:
                return False

        def switch_by_title(title_text):
            for i, handle in enumerate(handles):
                self.driver.switch_to.window(handle)
                if title_text.lower() in self.driver.title.lower():
                    return True
            return False

        def switch_by_url(url_text):
            for i, handle in enumerate(handles):
                self.driver.switch_to.window(handle)
                if url_text.lower() in self.driver.current_url.lower():
                    return True
            return False

        if index is not None:
            if switch_by_index(index):
                return True

        if title is not None:
            if switch_by_title(title):
                return True

        if url_contains is not None:
            if switch_by_url(url_contains):
                return True

        return False

    def new_tab(self, url=None):
        '''
        new_tab
        =======
        **Descrição:** Abre uma nova aba no Chrome.\n
        **Parâmetros:** url (opcional) - URL para carregar na nova aba
        '''
        self.driver.execute_script("window.open('');")
        self.driver.switch_to.window(self.driver.window_handles[-1])
        if url:
            self.driver.get(url)

    def close_current_tab(self):
        '''
        close_current_tab
        =================
        **Descrição:** Fecha a aba atual.\n
        **Retornos:** True se fechou, False se era a única aba
        '''
        if len(self.driver.window_handles) > 1:
            self.driver.close()
            self.driver.switch_to.window(self.driver.window_handles[-1])
            return True
        return False

    def js_script(self, script, *args):
        '''
        execute_script_bool
        ===================
        **Descrição:** Executa um script JavaScript e retorna um valor booleano.\n
        **Parâmetros:** 
            - script: Código JavaScript a ser executado (deve retornar um valor booleano)
            - *args: Argumentos opcionais para passar ao script\n
        **Retornos:** True ou False
        '''
        try:
            result = self.driver.execute_script(script, *args)
            return bool(result)
        except Exception as e:
            print(f"Erro ao executar script booleano:\nScript: {script}\nErro: {e}")
            return False

    def data_js_script(self, script, *args):
        '''
        execute_script_data
        ===================
        **Descrição:** Executa um script JavaScript e retorna dados estruturados (dict, list, etc).\n
        **Parâmetros:** 
            - script: Código JavaScript a ser executado (deve retornar dados estruturados)
            - *args: Argumentos opcionais para passar ao script\n
        **Retornos:** Dados retornados pelo script (dict, list, str, int, etc)
        '''
        try:
            return self.driver.execute_script(script, *args)
        except Exception as e:
            raise Exception(f"Erro ao executar script para dados:\nScript: {script}\nErro: {e}")