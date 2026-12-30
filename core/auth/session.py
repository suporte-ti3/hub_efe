"""Sessão em memória, com expiração e controle de acesso."""
import time
from threading import RLock

class Session:
    def __init__(self):
        self.lock = RLock()
        self.identity = None
        self.expires = 0

    def clear(self):
        with self.lock:
            self.identity = None
            self.expires = 0

    def start(self, identity, expires):
        with self.lock:
            self.identity = dict(identity)
            self.expires = expires

    def current(self):
        with self.lock:
            if time.time() >= self.expires:
                self.clear()
            return dict(self.identity) if self.identity else None

    def permits(self, roles=None):
        """Nega operações sem sessão válida ou função autorizada."""
        identity = self.current()
        return bool(identity and (roles is None or identity["role"] in roles))
