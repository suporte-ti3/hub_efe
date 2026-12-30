"""Autenticação Microsoft com renovação silenciosa e cache protegido."""
import time
import base64
from urllib.request import Request, urlopen
from threading import Lock
import msal
from .cache import create_cache
from .config import CLIENT_ID, TENANT_ID, AUTHORITY, SCOPES
from .permissions import resolve_role
from .session import Session

# 1. Configuração e validação de identidade
class MicrosoftAuth:
    def __init__(self):
        self.session = Session()
        self.login_lock = Lock()
        self.app = None
        self.next_check = 0
        self._graph_token = None

    def _client(self):
        """Inicializa MSAL sob demanda, sem fallback para cache em texto puro."""
        if self.app is None:
            self.app = msal.PublicClientApplication(
                CLIENT_ID, authority=AUTHORITY, token_cache=create_cache()
            )
        return self.app

    def _accept(self, result):
        """Aceita somente identidade e função válidas para este aplicativo."""
        claims = (result or {}).get("id_token_claims") or {}
        role = resolve_role(claims)
        expires = int(claims.get("exp", 0))
        if ("access_token" not in (result or {}) or claims.get("tid") != TENANT_ID
                or claims.get("aud") != CLIENT_ID or not claims.get("oid")
                or not role or expires <= time.time()):
            self.session.clear()
            return {"success": False, "message": "Sessão indisponível ou conta não autorizada. Entre novamente."}
        identity = {"name": claims.get("name") or "Funcionário",
                    "email": claims.get("preferred_username", ""),
                    "role": role, "id": claims["oid"]}
        self._graph_token = result['access_token']
        self.session.start(identity, expires)
        self.next_check = min(time.time() + 900, expires - 60)
        return {"success": True, "data": identity}

    # 2. Entrada interativa e restauração silenciosa
    def login(self):
        """Abre o navegador somente quando solicitado pelo usuário."""
        if not self.login_lock.acquire(blocking=False):
            return {"success": False, "message": "Autenticação em andamento."}
        try:
            self.session.clear()
            app = self._client()
            result = app.acquire_token_interactive(
                scopes=SCOPES, prompt="select_account", timeout=180
            )
            accepted = self._accept(result)
            if accepted["success"]:
                # Mantém apenas a identidade escolhida para a próxima abertura.
                for account in app.get_accounts():
                    if account.get("local_account_id") != accepted["data"]["id"]:
                        app.remove_account(account)
            return accepted
        except Exception:
            self.session.clear()
            return {"success": False, "message": "Não foi possível autenticar. Verifique a conexão e tente novamente."}
        finally:
            self.login_lock.release()

    def restore(self):
        """Solicita tokens atualizados à Microsoft, sem abrir o navegador."""
        with self.login_lock:
            try:
                app = self._client()
                accounts = app.get_accounts()
                if len(accounts) != 1:
                    self.session.clear()
                    return {"success": False, "message": "Entre com sua conta corporativa."}
                return self._accept(app.acquire_token_silent(
                    SCOPES, account=accounts[0], force_refresh=True
                ))
            except Exception:
                self.session.clear()
                return {"success": False, "message": "Não foi possível restaurar a sessão. Entre novamente."}

    def status(self):
        """Revalida periodicamente a sessão enquanto o Hub está aberto."""
        identity = self.session.current()
        if identity and time.time() < self.next_check:
            return identity
        if identity or self.next_check:
            result = self.restore()
            if result["success"]:
                return result["data"]
        return None

    def profile_photo(self):
        """Consulta a foto do próprio usuário; falhas mantêm o avatar padrão."""
        identity = self.session.current()
        token = self._graph_token
        if not identity or not token:
            return {"success": False}
        try:
            request = Request(
                "https://graph.microsoft.com/v1.0/me/photos/48x48/$value",
                headers={"Authorization": f"Bearer {token}"}
            )
            with urlopen(request, timeout=8) as response:
                mime = response.headers.get_content_type()
                data = response.read(512 * 1024 + 1)
            if mime not in ("image/jpeg", "image/png") or len(data) > 512 * 1024:
                return {"success": False}
            if self.session.current() != identity:
                return {"success": False}
            encoded = base64.b64encode(data).decode("ascii")
            return {"success": True, "data": f"data:{mime};base64,{encoded}"}
        except Exception:
            return {"success": False}

    # 3. Saída explícita
    def logout(self):
        """Remove as contas do cache do Hub, sem afetar outros aplicativos."""
        with self.login_lock:
            self.session.clear()
            self.next_check = 0
            try:
                app = self._client()
                for account in app.get_accounts():
                    app.remove_account(account)
                if app.get_accounts():
                    raise RuntimeError("Cache não esvaziado.")
                return {"success": True}
            except Exception:
                return {"success": False, "message": "Não foi possível limpar a sessão armazenada. Tente sair novamente."}
