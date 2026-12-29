"""Inicialização desktop do Hub EFE."""

import os
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import urlsplit, unquote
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


# 3. Servidor local: somente arquivos públicos da interface e chatbot
class HubHandler(SimpleHTTPRequestHandler):
    """Restringe o servidor aos módulos estáticos autorizados."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(BASE_DIR), **kwargs)

    def do_GET(self):
        self._serve(super().do_GET)

    def do_HEAD(self):
        self._serve(super().do_HEAD)

    def _serve(self, action):
        path = unquote(urlsplit(self.path).path)
        target = (BASE_DIR / path.lstrip("/")).resolve()
        allowed = [BASE_DIR / "interface", BASE_DIR / "chatbot"]
        if not any(root in target.parents for root in allowed) or not target.is_file():
            self.send_error(404)
            return
        action()


# 4. Inicialização da janela
def main():
    """Carrega a interface local em uma janela desktop."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), HubHandler)
    Thread(target=server.serve_forever, daemon=True).start()
    webview.create_window(
        "Hub EFE",
        f"http://127.0.0.1:{server.server_port}/interface/index.html",
        js_api=HubAPI(),
        width=1200,
        height=800,
        min_size=(800, 600),
    )
    try:
        webview.start(gui="edgechromium")
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
