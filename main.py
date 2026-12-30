"""Inicialização desktop do Hub EFE."""

import os
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from pathlib import Path

import webview
from core import persistence
from core.auth.microsoft import MicrosoftAuth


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

    def __init__(self):
        self._auth = MicrosoftAuth()

    def login(self):
        return self._auth.login()

    def restore_session(self):
        return self._auth.restore()

    def logout(self):
        return self._auth.logout()

    def profile_photo(self):
        return self._auth.profile_photo()

    def session_status(self):
        return {"success": True, "data": self._auth.status()}

    def load_preferences(self):
        if not self._auth.session.permits():
            return {"success": False, "message": "Acesso não autorizado ou sessão expirada."}
        return self._read(persistence.PREFERENCES, {})

    def save_preferences(self, data):
        if not self._auth.session.permits():
            return {"success": False, "message": "Acesso não autorizado ou sessão expirada."}
        return self._write(persistence.PREFERENCES, data, persistence.validate_preferences)

    def load_knowledge(self):
        if not self._auth.session.permits():
            return {"success": False, "message": "Acesso não autorizado ou sessão expirada."}
        return self._read(persistence.KNOWLEDGE)

    def save_knowledge(self, data):
        if not self._auth.session.permits(("AdminMaster", "Admin")):
            return {"success": False, "message": "Acesso não autorizado ou sessão expirada."}
        return self._write(persistence.KNOWLEDGE, data, persistence.validate_knowledge)

    def _read(self, path, default=None):
        try:
            return {"success": True, "data": persistence.read_json(path, default)}
        except Exception as error:
            return {"success": False, "message": str(error)}

    def _write(self, path, data, validator):
        try:
            validator(data)
            persistence.write_json(path, data)
            return {"success": True}
        except Exception as error:
            return {"success": False, "message": str(error)}

    def open_support(self):
        if not self._auth.session.permits():
            return {"success": False, "message": "Acesso não autorizado ou sessão expirada."}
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
        target = Path(self.translate_path(self.path)).resolve()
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
        f"http://127.0.0.1:{server.server_port}/interface/index.html?desktop=1",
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
