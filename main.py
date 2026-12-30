"""Inicialização desktop do Hub EFE."""

import os
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread, RLock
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
        self._onvio = None
        self._onvio_owner = None
        self._onvio_lock = RLock()
        self._window = None
        self._das = None
        self._das_owner = None
        self._xml = None
        self._xml_owner = None

    def login(self):
        return self._auth.login()

    def restore_session(self):
        return self._auth.restore()

    def logout(self):
        with self._onvio_lock:
            if not self._can_close():
                return {"success": False, "message": "Aguarde a conclusão da automação."}
            self._reset_onvio()
            self._das = None
            self._das_owner = None
            self._xml = None
            self._xml_owner = None
            return self._auth.logout()

    def _reset_onvio(self):
        if self._onvio:
            self._onvio.cleanup()
        self._onvio = None
        self._onvio_owner = None

    def _can_close(self):
        with self._onvio_lock:
            return (not self._onvio or self._onvio._can_close()) and (not self._das or not self._das.status()["active"]) and (not self._xml or not self._xml.status()["active"])

    def _onvio_call(self, method, *args):
        """Isola os dados do robô por sessão corporativa."""
        with self._onvio_lock:
            identity = self._auth.session.current()
            if not identity:
                raise PermissionError("Sessão indisponível.")
            if self._onvio_owner != identity["id"]:
                if not self._can_close():
                    raise RuntimeError("Execução anterior em andamento.")
                self._reset_onvio()
                from applications.rpas.onvio_solicitacoes_gerais.api import OnvioAPI
                self._onvio = OnvioAPI(self._window)
                self._onvio_owner = identity["id"]
            return getattr(self._onvio, method)(*args)

    def onvio_metadata(self):
        return self._onvio_call("metadata")

    def onvio_clients(self):
        return self._onvio_call("clients")

    def onvio_import_clients(self):
        return self._onvio_call("import_clients")

    def onvio_attachments(self):
        return self._onvio_call("attachments")

    def onvio_clear_files(self):
        return self._onvio_call("clear_files")

    def onvio_start(self, data):
        return self._onvio_call("start", data)

    def onvio_status(self):
        return self._onvio_call("status")

    def onvio_report(self):
        return self._onvio_call("report")


    def _das_call(self, method, *args):
        """Isola o controlador DAS por conta e impede operações concorrentes."""
        try:
            with self._onvio_lock:
                identity = self._auth.session.current()
                if not identity:
                    raise PermissionError("Sessão indisponível.")
                if self._das_owner != identity["id"]:
                    if not self._can_close():
                        raise RuntimeError("Operação em andamento.")
                    from applications.rpas.movimentacao_das_pgdas.api import DasAPI
                    self._das = DasAPI(self._window)
                    self._das_owner = identity["id"]
                if method == "start" and not self._can_close():
                    raise RuntimeError("Operação em andamento.")
                return {"success": True, "data": getattr(self._das, method)(*args)}
        except Exception as error:
            return {"success": False, "message": str(error)}

    def das_metadata(self):
        return self._das_call("metadata")

    def das_refresh(self):
        return self._das_call("refresh")

    def das_select(self):
        return self._das_call("select")

    def das_start(self, data):
        return self._das_call("start", data)

    def das_status(self):
        return self._das_call("status")

    def _xml_call(self, method, *args):
        try:
            with self._onvio_lock:
                identity = self._auth.session.current()
                if not identity:
                    raise PermissionError("Sessão indisponível.")
                if self._xml_owner != identity["id"]:
                    if not self._can_close():
                        raise RuntimeError("Operação em andamento.")
                    from applications.rpas.organizador_xml_servicos.api import XmlAPI
                    self._xml = XmlAPI(self._window)
                    self._xml_owner = identity["id"]
                if method == "start" and not self._can_close():
                    raise RuntimeError("Operação em andamento.")
                return {"success": True, "data": getattr(self._xml, method)(*args)}
        except Exception as error:
            return {"success": False, "message": str(error)}

    def xml_metadata(self):
        return self._xml_call("metadata")

    def xml_select(self, kind):
        return self._xml_call("select", kind)

    def xml_start(self, competence):
        return self._xml_call("start", competence)

    def xml_status(self):
        return self._xml_call("status")

    def xml_cancel(self):
        return self._xml_call("cancel")

    def _usage_path(self):
        """Histórico local separado pelo identificador da conta Microsoft."""
        import hashlib
        identity = self._auth.session.current()
        if not identity:
            raise PermissionError("Sessão indisponível.")
        key = hashlib.sha256(identity["id"].encode("utf-8")).hexdigest()
        return persistence.PREFERENCES.parent / "usage" / (key + ".json")

    def load_automation_usage(self):
        try:
            return self._read(self._usage_path(), {})
        except Exception as error:
            return {"success": False, "message": str(error)}

    def record_automation_usage(self, automation_id):
        """Registra abertura da ferramenta, não envio de solicitações."""
        import time
        try:
            if automation_id not in ("onvio_solicitacoes_gerais", "movimentacao_das_pgdas", "onvio_alerta_pendencias", "organizador_xml_servicos"):
                raise ValueError("Automação desconhecida.")
            path = self._usage_path()
            with persistence.LOCK:
                data = persistence.read_json(path, {})
                data[automation_id] = int(time.time() * 1000)
                persistence.write_json(path, data)
            return {"success": True}
        except Exception as error:
            return {"success": False, "message": str(error)}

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
    api = HubAPI()
    window = webview.create_window(
        "Hub EFE",
        f"http://127.0.0.1:{server.server_port}/interface/index.html?desktop=1",
        js_api=api,
        width=1200,
        height=800,
        min_size=(800, 600),
    )
    api._window = window
    window.events.closing += api._can_close
    try:
        webview.start(gui="edgechromium")
    finally:
        api._reset_onvio()
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
