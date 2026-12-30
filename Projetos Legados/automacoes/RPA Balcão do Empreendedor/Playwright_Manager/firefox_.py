# firefox_.py
try:
    from .base_manager import BaseManager
except ImportError:
    from base_manager import BaseManager


class Firefox_Manager(BaseManager):
    """
    Gerenciador para Firefox usando Playwright.

    Aceita preferências via `prefs` (mapeadas para `firefox_user_prefs`).
    O parâmetro `channel` **não é suportado** — se informado, gera
    `ValueError`.

    Exemplo
    -------
    >>> from Playwright_Manager.firefox_ import Firefox_Manager
    >>> fm = Firefox_Manager(
    ...     url="https://example.com",
    ...     prefs={"browser.download.folderList": 2},
    ...     headless=False,
    ... )
    >>> fm.wait_for_element("//h1")
    >>> fm.close()
    """

    browser_type = "firefox"