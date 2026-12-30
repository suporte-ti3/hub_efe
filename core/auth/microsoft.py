"""Login interativo Microsoft usando MSAL e navegador externo."""
import time
from threading import Lock
import msal
from .config import CLIENT_ID, TENANT_ID, AUTHORITY, SCOPES
from .permissions import resolve_role
from .session import Session

class MicrosoftAuth:
    def __init__(self):
        self.session = Session()
        self.login_lock = Lock()

    def login(self):
        """Autentica sem segredo de cliente e sem cache persistente."""
        if not self.login_lock.acquire(blocking=False):
            return {"success": False, "message": "Já existe uma autenticação em andamento."}
        try:
            self.session.clear()
            app = msal.PublicClientApplication(CLIENT_ID, authority=AUTHORITY)
            result = app.acquire_token_interactive(
                scopes=SCOPES, prompt="select_account", timeout=180
            )
            if "access_token" not in result:
                return {"success": False, "message": "Login não concluído. Verifique a atribuição no Entra ID e tente novamente."}
            # MSAL processa o ID token recebido pelo fluxo de autenticação.
            claims = result.get("id_token_claims") or {}
            role = resolve_role(claims)
            expires = int(claims.get("exp", 0))
            if (claims.get("tid") != TENANT_ID or claims.get("aud") != CLIENT_ID
                    or not claims.get("oid") or not role or expires <= time.time()):
                return {"success": False, "message": "Conta ou função não autorizada no Hub EFE."}
            identity = {"name": claims.get("name") or "Funcionário",
                        "email": claims.get("preferred_username", ""),
                        "role": role, "id": claims["oid"]}
            self.session.start(identity, expires)
            return {"success": True, "data": identity}
        except Exception:
            return {"success": False, "message": "Não foi possível autenticar. Verifique a conexão e tente novamente."}
        finally:
            self.login_lock.release()

    def logout(self):
        """Encerra a sessão local, sem desconectar outros aplicativos Microsoft."""
        with self.login_lock:
            self.session.clear()
        return {"success": True}
