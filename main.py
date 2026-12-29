"""Inicialização desktop do Hub EFE."""

import os
from pathlib import Path

import webview


# 1. Configurações da aplicação
BASE_DIR = Path(__file__).resolve().parent
INTERFACE = BASE_DIR / "interface" / "index.html"
SUPPORT_URL = (
    "msteams://teams.microsoft.com/l/app/"
    "cdd3ddf1-2c49-4906-8c9d-587ab8dbc44e"
    "?tenantId=672acbea-b616-4c77-b783-a4d3183c13ad"
)


# 2. Comunicação entre interface e Windows
class HubAPI:
    """Expõe somente operações autorizadas à interface."""

    def open_support(self):
        """Solicita ao Windows a abertura do suporte no Teams."""
        try:
            os.startfile(SUPPORT_URL)
            return {"success": True}
        except (OSError, AttributeError) as error:
            return {"success": False, "message": str(error)}


# 3. Inicialização da janela
def main():
    """Carrega a interface local em uma janela desktop."""
    webview.create_window(
        "Hub EFE",
        str(INTERFACE),
        js_api=HubAPI(),
        width=1200,
        height=800,
        min_size=(800, 600),
    )
    webview.start(http_server=True, gui="edgechromium")


if __name__ == "__main__":
    main()
