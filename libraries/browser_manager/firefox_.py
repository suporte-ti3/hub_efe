from selenium import webdriver
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.firefox.service import Service
import os

downloads = os.path.expanduser("~/Downloads")

class Firefox_Manager:
    def __init__(self, arg_options=None, prefs=None, url=None, destination=downloads, waiting=30):
        """
        Firefox_Manager
        ===============
        **Descrição:** Gerencia instâncias do Firefox para automação.\n
        **Parâmetros:**
            - arg_options: Lista de argumentos de linha de comando
            - prefs: Dicionário de preferências do Firefox
            - url: URL inicial
            - destination: Pasta de download
            - waiting: Tempo máximo de espera (segundos)
        """
        if url is None:
            raise ValueError("É necessário definir a url da página inicial da instância!")
        self.arg_options = arg_options if arg_options else []
        self.prefs = prefs if prefs else {}
        self.url = url
        self.waiting = waiting
        self.destination = destination
        self.driver, self.wait = self.start_firefox()

    def config_options(self):
        """
        config_options
        ==============
        **Descrição:** Cria um objeto de opções do Firefox.
        
        **Exemplos de argumentos:**
            '--headless'
            '--width=1500'
            '--height=1080'
            '--private'
            '--safe-mode'
        
        **Exemplos de preferências:**
            "browser.download.folderList": 2
            "browser.download.dir": "/caminho/para/downloads"
            "browser.download.useDownloadDir": True
            "browser.helperApps.neverAsk.saveToDisk": "application/pdf,image/jpeg"
            "pdfjs.disabled": True
        """
        options = Options()
        
        if self.prefs:
            for key, value in self.prefs.items():
                options.set_preference(key, value)
        
        if self.arg_options:
            for arg in self.arg_options:
                options.add_argument(arg)
        
        options.set_preference("browser.download.folderList", 2)
        options.set_preference("browser.download.dir", self.destination)
        options.set_preference("browser.download.useDownloadDir", True)
        options.set_preference("browser.helperApps.neverAsk.saveToDisk", 
                              "application/octet-stream,application/pdf,image/jpeg,image/png")
        options.set_preference("pdfjs.disabled", True)
        
        return options

    def start_firefox(self):
        """
        start_firefox
        =============
        **Descrição:** Abre uma instância do Firefox.\n
        **Retornos:** driver, wait
        """
        self.options = self.config_options()
        
        try:
            driver = webdriver.Firefox(options=self.options)
        except Exception as e:
            raise (f'Não foi possível iniciar uma instância para o navegador, verifique se o firefox está instalado ná máquina\n'
                   f'Link instalador do firefox: https://www.firefox.com/pt-BR/download/windows/\n'
                   f'Erro: {e}')
        
        if self.url:
            driver.get(self.url)
        
        wait = WebDriverWait(driver, self.waiting)
        return driver, wait

    def get_cookies(self):
        '''
        get_cookies
        ============
        **Descrição:** Retorna os cookies da página.\n
        **Retornos:** str
        '''
        try:
            cookies = self.driver.get_cookies()
            return "; ".join([f"{c['name']}={c['value']}" for c in cookies])
        except Exception as e:
            raise (f"Não foi possível listar os cookies da página web!\nErro: {e}")

    def button_click(self, xpath):
        '''
        button_click
        ============
        **Descrição:** Clica em um botão da página apartir do xpath.\n
        **Parâmetros:** xpath do elemento da web.
        '''
        btn = self.wait.until(
                        EC.element_to_be_clickable((By.XPATH, xpath))
                    )
        try:
            btn.click()
        except Exception as e:
            raise (f'Não foi possível clicar no elemento {btn}!\nErro: {e}')

    def await_element(self, xpath):
        '''
        await_element
        =============
        **Descrição:** Aguarda um elemento da página web ficar visível.\n
        **Parâmetros:** Xpath do elemento.\n
        **Retornos:** bool
        '''
        try:
            element = self.wait.until(
                EC.visibility_of_element_located((By.XPATH, xpath))
            )
            return True if element else False
        except:
            return False

    def get_entry(self, xpath, text):
        '''
        get_entry
        =========
        **Descrição:** Envia um texto a uma seção de entrada de dados da página web.\n
        **Parâmetros:** Xpath do elemento de entrada, texto a ser enviado.\n
        '''
        element = self.wait.until(
                EC.visibility_of_element_located((By.XPATH, xpath))
            )
        try:
            element.clear()
            element.send_keys(text)
        except Exception as e:
            raise (f'Não foi possível localizar o elemento {element}!\nErro: {e}')

    def switch_tab(self, index=None, title=None, url_contains=None):
        '''Alterna entre abas (mesma lógica do Chrome)'''
        handles = self.driver.window_handles
        
        if not handles:
            return False

        def switch_by_index(idx):
            if 0 <= idx < len(handles):
                self.driver.switch_to.window(handles[idx])
                return True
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

        if index is not None and switch_by_index(index):
            return True
        if title is not None and switch_by_title(title):
            return True
        if url_contains is not None and switch_by_url(url_contains):
            return True
        
        return False

    def new_tab(self, url=None):
        '''Abre uma nova aba no Firefox'''
        self.driver.execute_script("window.open('');")
        self.driver.switch_to.window(self.driver.window_handles[-1])
        if url:
            self.driver.get(url)

    def close_current_tab(self):
        '''Fecha a aba atual'''
        if len(self.driver.window_handles) > 1:
            self.driver.close()
            self.driver.switch_to.window(self.driver.window_handles[-1])
            return True
        return False

    def screenshot(self, filename="screenshot.png"):
        '''Tira screenshot da página'''
        self.driver.save_screenshot(filename)

    def close(self):
        '''Fecha o navegador'''
        if self.driver:
            self.driver.quit()