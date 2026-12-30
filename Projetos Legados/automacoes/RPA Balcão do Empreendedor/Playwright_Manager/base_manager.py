# base_manager.py
import logging
import os
from Execution_Logger import tracked

from playwright.sync_api import (
    sync_playwright,
    TimeoutError as PlaywrightTimeoutError,
    Error as PlaywrightError,
)

downloads = os.path.expanduser("~/Downloads")

_logger = logging.getLogger("playwright_manager")


class BaseManager:
    """
    Classe base para gerenciamento de navegadores com Playwright.

    Parâmetros
    ----------
    url : str
        URL inicial obrigatória.
    arg_options : list, opcional
        Lista de argumentos extras para o navegador.
    prefs : dict, opcional
        Preferências do Firefox (`firefox_user_prefs`).
        Não se aplica ao Chromium (use `arg_options`).
    destination : str, opcional
        Pasta de download (criada automaticamente se não existir).
    waiting : int, opcional
        Timeout padrão em **segundos**.
    headless : bool ou None, opcional
        Se `None`, detecta `--headless` em `arg_options`.
    dialog_handler : str, callable ou None, opcional
        None (padrão)  → não registra handler; o Playwright dispensa
                         automaticamente os diálogos (comportamento nativo).
        "accept"       → registra handler que aceita todos os diálogos.
        "dismiss"      → registra handler que dispensa todos os diálogos.
        "manual"       → idêntico a None (apenas documenta a intenção).
        callable       → função que recebe `dialog`; deve chamar
                         `dialog.accept()` ou `dialog.dismiss()`.
                         Se a função lançar exceção, o diálogo é
                         automaticamente dispensado (fallback).
    channel : str, opcional
        Canal do Chromium (ex.: "chrome", "msedge").
        **Não suportado no Firefox** — se informado, gera `ValueError`.
    **kwargs
        Repassados para `launch()` do Playwright (ex.: slow_mo, proxy).
    """

    browser_type = None  # "chromium" ou "firefox"

    def __init__(
        self,
        url=None,
        arg_options=None,
        prefs=None,
        destination=downloads,
        waiting=30,
        headless=None,
        dialog_handler=None,
        channel=None,
        diagnostics=None,
        **kwargs,
    ):
        if not url:
            raise ValueError("URL obrigatória!")
        self.diagnostics = diagnostics
        self.url = url
        self.arg_options = arg_options or []
        self.prefs = prefs or {}
        self.destination = destination
        self.waiting = waiting  # segundos
        self.kwargs = kwargs
        if dialog_handler not in (None, "manual", "accept", "dismiss") and not callable(dialog_handler):
            raise ValueError("dialog_handler inválido")
        self.dialog_handler = dialog_handler
        self.channel = channel

        if headless is None:
            headless = any(
                arg in ("--headless", "--headless=new") for arg in self.arg_options
            )
        self.headless = headless

        # Remove os argumentos de headless dos arg_options: o Playwright já
        # recebe essa informação via launch(headless=...). Manter ambos é
        # redundante e pode conflitar quando o usuário passa, por exemplo,
        # headless=False junto com "--headless" nos argumentos.
        self.arg_options = [
            arg
            for arg in self.arg_options
            if arg not in ("--headless", "--headless=new")
        ]

        self._playwright = None
        self.browser = None
        self.context = None
        self.page = None
        self._last_download_error = None
        self._last_download_path = None
        self._download_counter = 0

        self._start_browser()

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _timeout_ms(self, timeout=None):
        """Converte timeout público (segundos) para milissegundos."""
        seconds = timeout if timeout is not None else self.waiting
        return int(seconds * 1000)

    def _full_selector(self, selector, selector_type="xpath"):
        if selector_type == "xpath":
            return f"xpath={selector}"
        elif selector_type == "css":
            return selector
        raise ValueError("selector_type deve ser 'xpath' ou 'css'")

    def _locator(self, selector, selector_type="xpath"):
        return self.page.locator(self._full_selector(selector, selector_type))

    # ------------------------------------------------------------------
    # Inicialização
    # ------------------------------------------------------------------
    def _register_page_handlers(self, page):
        page.on("download", self._handle_download)
        if self.diagnostics is not None:
            self.diagnostics.attach(page)
        if self.dialog_handler not in (None, "manual"):
            page.on("dialog", self._handle_dialog)

    def _handle_download(self, download):
        try:
            os.makedirs(self.destination, exist_ok=True)
            filename = download.suggested_filename or "download"
            stem, ext = os.path.splitext(filename)

            self._download_counter += 1
            path = os.path.join(self.destination, filename)
            counter = 1
            while os.path.exists(path):
                path = os.path.join(
                    self.destination,
                    f"{stem} ({self._download_counter}_{counter}){ext}",
                )
                counter += 1

            download.save_as(path)
            self._last_download_path = path
        except Exception as e:
            self._last_download_error = e
            _logger.error("Erro ao salvar download: %s", e)

    def _handle_dialog(self, dialog):
        try:
            if self.dialog_handler == "accept":
                dialog.accept()
            elif self.dialog_handler == "dismiss":
                dialog.dismiss()
            elif callable(self.dialog_handler):
                try:
                    self.dialog_handler(dialog)
                except Exception as e:
                    _logger.error(
                        "Handler de diálogo lançou exceção: %s. "
                        "Dispensando diálogo como fallback.",
                        e,
                    )
                    dialog.dismiss()
            # "manual" ou None → nenhum handler registrado
        except Exception as e:
            _logger.error("Erro ao tratar diálogo: %s", e)

    def _on_new_page(self, page):
        self._register_page_handlers(page)

    def _start_browser(self):
        try:
            self._playwright = sync_playwright().start()
            browser_launcher = getattr(self._playwright, self.browser_type)

            launch_options = {
                "headless": self.headless,
                "args": self.arg_options,
                **self.kwargs,
            }
            if self.channel:
                if self.browser_type != "chromium":
                    raise ValueError(
                        "'channel' só é válido para o Chromium (ex.: 'chrome', 'msedge'). "
                        "Não é suportado no Firefox."
                    )
                launch_options["channel"] = self.channel
            if self.browser_type == "firefox" and self.prefs:
                launch_options["firefox_user_prefs"] = self.prefs

            self.browser = browser_launcher.launch(**launch_options)
            self.context = self.browser.new_context(accept_downloads=True, no_viewport=True)
            self.context.on("page", self._on_new_page)

            # new_page() dispara o evento "page", que já registra os handlers
            # via _on_new_page — não registrar novamente aqui.
            self.page = self.context.new_page()

            self.page.goto(
                self.url, wait_until="load", timeout=self._timeout_ms()
            )
        except Exception as e:
            if self.diagnostics is not None:
                self.diagnostics.capture(e, self.page)
            self.close()
            raise RuntimeError(
                f"Não foi possível iniciar o {self.browser_type}. "
                f"Verifique se o Playwright está instalado corretamente "
                f"(pip install playwright && playwright install).\n"
                f"Erro original: {e}"
            ) from e

    # ------------------------------------------------------------------
    # Navegação e abas
    # ------------------------------------------------------------------
    @tracked
    def goto(self, url, wait_until="load", timeout=None):
        """Navega a página ativa para a URL informada (timeout em segundos)."""
        self.page.goto(
            url, wait_until=wait_until, timeout=self._timeout_ms(timeout)
        )

    @tracked
    def new_tab(self, url=None):
        """Cria uma nova aba e, opcionalmente, navega para a URL."""
        new_page = self.context.new_page()
        if url:
            try:
                new_page.goto(
                    url, wait_until="load", timeout=self._timeout_ms()
                )
            except Exception:
                new_page.close()
                raise
        self.page = new_page
        return new_page

    @tracked
    def switch_tab(self, index=None, title=None, url_contains=None):
        """
        Alterna para outra aba. Ignora páginas fechadas.
        Prioridade: index > title > url_contains.
        Retorna True se encontrou, False caso contrário.
        """
        pages = [p for p in self.context.pages if not p.is_closed()]
        for i, p in enumerate(pages):
            try:
                if index is not None and i == index:
                    self.page = p
                    p.bring_to_front()
                    return True
                if title is not None and title.lower() in p.title().lower():
                    self.page = p
                    p.bring_to_front()
                    return True
                if url_contains is not None and url_contains.lower() in p.url.lower():
                    self.page = p
                    p.bring_to_front()
                    return True
            except PlaywrightError:
                continue
        return False

    def close_current_tab(self):
        """Fecha a aba atual. Retorna True se fechou, False se era a única."""
        pages = [p for p in self.context.pages if not p.is_closed()]
        if len(pages) > 1:
            try:
                self.page.close()
            except PlaywrightError:
                pass
            remaining = [p for p in self.context.pages if not p.is_closed()]
            if remaining:
                self.page = remaining[0]
                return True
        return False

    # ------------------------------------------------------------------
    # Interação com elementos
    # ------------------------------------------------------------------
    @tracked
    def click(
        self,
        selector,
        selector_type="xpath",
        button="left",
        click_count=1,
        wait_navigation=False,
        timeout=None,
        expect_popup=False,
    ):
        """
        Clica em um elemento.

        wait_navigation : bool
            Padrão: False. Executa o clique e retorna imediatamente.
            Se informado explicitamente como True, captura a URL antes do
            clique e aguarda a mudança de URL usando `page.wait_for_url()`
            com predicado de diferença — substituição recomendada para o
            depreciado `expect_navigation()`. Se a URL não mudar (ex.:
            clique em SPA que não altera a URL), a espera termina
            silenciosamente após o timeout.
        expect_popup : bool
            Se True, usa `page.expect_popup()` para aguardar a nova aba e
            retorna a Page resultante.
        timeout : int
            Timeout em segundos.
        """
        timeout_ms = self._timeout_ms(timeout)
        locator = self._locator(selector, selector_type)

        if expect_popup:
            with self.page.expect_popup(timeout=timeout_ms) as popup_info:
                locator.click(
                    button=button,
                    click_count=click_count,
                    timeout=timeout_ms,
                )
            new_page = popup_info.value
            self.page = new_page
            try:
                new_page.wait_for_load_state("load", timeout=timeout_ms)
            except PlaywrightTimeoutError:
                pass
            return new_page

        old_url = self.page.url
        locator.click(
            button=button, click_count=click_count, timeout=timeout_ms
        )

        if wait_navigation:
            try:
                self.page.wait_for_url(
                    lambda url: url != old_url, timeout=timeout_ms
                )
            except PlaywrightTimeoutError:
                # Navegação não detectada (SPA, mesma URL, etc.)
                # Limitação documentada.
                pass
        return None

    @tracked
    def fill(self, selector, text, selector_type="xpath", timeout=None):
        """Preenche um campo de texto, substituindo o conteúdo anterior."""
        self._locator(selector, selector_type).fill(
            text, timeout=self._timeout_ms(timeout)
        )

    @tracked
    def execute_js(self, script, *args):
        """Executa JavaScript na página ativa e retorna o resultado."""
        if len(args) > 1:
            raise ValueError("execute_js aceita no máximo um argumento JavaScript")
        return self.page.evaluate(script, *args)

    # ------------------------------------------------------------------
    # Verificações de conteúdo
    # ------------------------------------------------------------------
    @tracked
    def check_page_content(
        self,
        element=None,
        check="element",
        text=None,
        selector_type="xpath",
        timeout=None,
        visible=False,
    ):
        """
        Verifica presença de elementos ou textos na página respeitando
        um timeout (em segundos).

        check:
            "element"     → True se o elemento aparecer dentro do timeout.
            "not_element" → True se o elemento não existir/desaparecer.
            "text"        → True se o texto aparecer dentro do timeout.
            "not_text"    → True se o texto estiver ausente do início
                            ou desaparecer dentro do timeout.

        Erros de seletor inválido ou script JS inválido são propagados
        (não são convertidos em False). Apenas timeouts retornam False.
        """
        timeout_ms = self._timeout_ms(timeout)

        if check in ("element", "not_element"):
            if not element:
                raise ValueError(
                    f"'element' é obrigatório para check='{check}'."
                )
            state = ("visible" if visible else "attached") if check == "element" else ("hidden" if visible else "detached")
            try:
                self.page.wait_for_selector(
                    self._full_selector(element, selector_type),
                    state=state,
                    timeout=timeout_ms,
                )
                return True
            except PlaywrightTimeoutError:
                return False
            # PlaywrightError (seletor inválido, etc.) propaga.

        if check in ("text", "not_text"):
            if text is None:
                raise ValueError(
                    f"'text' é obrigatório para check='{check}'."
                )

            if element:
                if check == "not_text":
                    try:
                        self.page.wait_for_selector(
                            self._full_selector(element, selector_type),
                            state="attached",
                            timeout=timeout_ms,
                        )
                    except PlaywrightTimeoutError:
                        return False  # elemento não existe → not_text inválido

                if selector_type == "xpath":
                    get_el = (
                        "document.evaluate(args.sel, document, null, "
                        "XPathResult.FIRST_ORDERED_NODE_TYPE, null).singleNodeValue"
                    )
                else:
                    get_el = "document.querySelector(args.sel)"
            else:
                get_el = "document.body"

            if check == "text":
                js = f"""(args) => {{
                    const el = {get_el};
                    return el ? el.innerText.includes(args.text) : false;
                }}"""
            else:  # not_text
                js = f"""(args) => {{
                    const el = {get_el};
                    return el ? !el.innerText.includes(args.text) : false;
                }}"""

            try:
                self.page.wait_for_function(
                    js,
                    arg={"sel": element, "text": text},
                    timeout=timeout_ms,
                )
                return True
            except PlaywrightTimeoutError:
                return False
            # PlaywrightError (script inválido, etc.) propaga.

        raise ValueError(
            "check inválido. Use 'element', 'not_element', 'text' ou 'not_text'."
        )

    @tracked
    def wait_for_element(
        self,
        selector,
        state="visible",
        selector_type="xpath",
        timeout=None,
    ):
        """
        Aguarda um elemento atingir um estado do Playwright.

        state: "visible" | "hidden" | "attached" | "detached"
        Retorna True se o estado foi atingido, False em caso de timeout.
        """
        full = self._full_selector(selector, selector_type)
        try:
            self.page.wait_for_selector(
                full, state=state, timeout=self._timeout_ms(timeout)
            )
            return True
        except PlaywrightTimeoutError:
            return False

    # ------------------------------------------------------------------
    # Extração de informações
    # ------------------------------------------------------------------
    @tracked
    def require_element(self, selector, state="visible", selector_type="xpath", timeout=None):
        """Aguarda o estado solicitado; propaga timeout para etapas obrigatórias."""
        self._locator(selector, selector_type).wait_for(
            state=state, timeout=self._timeout_ms(timeout)
        )
        return True

    def get_page_title(self):
        return self.page.title()

    def get_page_url(self):
        return self.page.url

    def get_page_text(self):
        return self.page.inner_text("body")

    def get_page_description(self):
        """
        Retorna o conteúdo de <meta name="description"> ou,
        como fallback, <meta property="og:description">.
        Retorna string vazia se nenhum for encontrado.
        """
        try:
            meta = self.page.locator('meta[name="description"]')
            if meta.count() > 0:
                content = meta.first.get_attribute("content")
                if content:
                    return content
            og = self.page.locator('meta[property="og:description"]')
            if og.count() > 0:
                content = og.first.get_attribute("content")
                if content:
                    return content
        except PlaywrightError:
            pass
        return ""

    def get_page_cookies(self, as_string=True):
        cookies = self.context.cookies()
        if as_string:
            return "; ".join(f"{c['name']}={c['value']}" for c in cookies)
        return cookies

    def get_cookie_value(self, name):
        for cookie in self.context.cookies():
            if cookie["name"] == name:
                return cookie["value"]
        return None

    def get_element_info(
        self, selector, selector_type="xpath", attribute=None, timeout=None
    ):
        """
        Obtém informações de um elemento.

        Retorna dicionário com: text, tag, attributes, visible, value
        e, se solicitado, attribute_value.
        Retorna None se o elemento não existir dentro do timeout.
        """
        timeout_ms = self._timeout_ms(timeout)
        try:
            el = self._locator(selector, selector_type).first
            el.wait_for(state="attached", timeout=timeout_ms)
        except PlaywrightTimeoutError:
            return None

        tag = (el.evaluate("node => node.tagName") or "").lower()
        info = {
            "text": el.inner_text(),
            "tag": tag,
            "attributes": el.evaluate(
                "node => Object.fromEntries("
                "Array.from(node.attributes).map(a => [a.name, a.value]))"
            ),
            "visible": el.is_visible(),
            "value": None,
        }

        if tag in ("input", "textarea", "select"):
            try:
                info["value"] = el.input_value()
            except PlaywrightError:
                info["value"] = el.get_attribute("value")
        else:
            info["value"] = el.get_attribute("value")

        if attribute:
            info["attribute_value"] = el.get_attribute(attribute)
        return info

    def screenshot(self, path=None, full_page=False):
        """
        Captura screenshot da página ativa.
        path=None → "screenshot.png" | full_page=True → página inteira.
        """
        self.page.screenshot(
            path=path or "screenshot.png", full_page=full_page
        )

    # ------------------------------------------------------------------
    # Encerramento
    # ------------------------------------------------------------------
    def close(self):
        """
        Encerra o contexto, o navegador e o Playwright, liberando recursos.

        Ordem: context → browser → playwright.stop().
        Falhas em uma etapa não impedem as seguintes.
        """
        if self.context:
            try:
                self.context.close()
            except Exception as e:
                _logger.debug("Falha ao fechar contexto: %s", e)
            self.context = None

        if self.browser:
            try:
                self.browser.close()
            except Exception as e:
                _logger.debug("Falha ao fechar navegador: %s", e)
            self.browser = None

        if self._playwright:
            try:
                self._playwright.stop()
            except Exception as e:
                _logger.debug("Falha ao parar Playwright: %s", e)
            self._playwright = None

        self.page = None