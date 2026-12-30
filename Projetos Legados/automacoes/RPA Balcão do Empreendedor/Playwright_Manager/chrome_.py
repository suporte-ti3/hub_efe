# chrome_.py
try:
    from .base_manager import BaseManager
except ImportError:
    from base_manager import BaseManager


class Chrome_Manager(BaseManager):
    """
    Gerenciador para Chromium/Chrome usando Playwright.

    Por padrão usa o Chromium embarcado do Playwright.
    Para usar o Google Chrome instalado no sistema, passe `channel="chrome"`.
    Para usar o Microsoft Edge, passe `channel="msedge"`.

    O parâmetro `channel` **não é suportado no Firefox** (gera ValueError).

    Exemplo
    -------
    >>> from Playwright_Manager.chrome_ import Chrome_Manager
    >>> cm = Chrome_Manager(url="https://example.com", headless=False)
    >>> cm_sys = Chrome_Manager(url="https://example.com", channel="chrome")
    >>> cm.close(); cm_sys.close()
    """

    browser_type = "chromium"