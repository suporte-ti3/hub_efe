r"""Acesso seguro ao banco KeePass usado pelo aplicativo.

O segredo nunca possui valor padrão no código. Em desenvolvimento, as variáveis
podem ficar em ``.env`` na raiz do projeto. No aplicativo instalado, o arquivo
fica em ``%LOCALAPPDATA%\Downloader\.env``, fora da pasta ``app`` substituída
pelo Launcher durante uma atualização.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from pykeepass import PyKeePass


DEFAULT_KEEPASS_DATABASE_PATH = (
    r"Z:\Comum\TI\Certificados\senhas_certificados_legalizacao.kdbx"
)
ENV_FILE_VARIABLE = "DOWNLOAD_NSE_ENV_FILE"
KEEPASS_PATH_VARIABLE = "KEEPASS_DATABASE_PATH"
KEEPASS_PASSWORD_VARIABLE = "KEEPASS_MASTER_PASSWORD"


class KeepassConfigurationError(RuntimeError):
    """Indica configuração ausente, sem revelar valores sensíveis."""


def _env_file_candidates() -> list[Path]:
    """Retorna locais de configuração do mais específico ao padrão."""

    candidates: list[Path] = []

    explicit_path = os.getenv(ENV_FILE_VARIABLE)
    if explicit_path:
        candidates.append(Path(explicit_path).expanduser())

    if getattr(sys, "frozen", False):
        executable_dir = Path(sys.executable).resolve().parent

        # Instalação esperada: Downloader\app\DownloadNFSe.exe.
        candidates.append(executable_dir.parent / ".env")

        local_app_data = os.getenv("LOCALAPPDATA")
        if local_app_data:
            candidates.append(Path(local_app_data) / "Downloader" / ".env")
    else:
        candidates.append(Path(__file__).resolve().parent / ".env")

    # Mantém a ordem sem tentar carregar o mesmo caminho duas vezes.
    return list(dict.fromkeys(path.resolve() for path in candidates))


def _load_external_configuration() -> Path | None:
    """Carrega o primeiro .env encontrado sem sobrescrever o ambiente."""

    for env_path in _env_file_candidates():
        if env_path.is_file():
            load_dotenv(dotenv_path=env_path, override=False)
            return env_path
    return None


LOADED_ENV_FILE = _load_external_configuration()


class GetterSenhas:
    def __init__(self, path: str | os.PathLike[str] | None = None, password: str | None = None):
        resolved_path = str(
            path
            or os.getenv(KEEPASS_PATH_VARIABLE)
            or DEFAULT_KEEPASS_DATABASE_PATH
        ).strip()
        resolved_password = (
            password if password is not None else os.getenv(KEEPASS_PASSWORD_VARIABLE)
        )

        if not resolved_password:
            expected_locations = ", ".join(str(item) for item in _env_file_candidates())
            raise KeepassConfigurationError(
                f"Configuração ausente: defina {KEEPASS_PASSWORD_VARIABLE} no ambiente "
                f"ou em um arquivo .env ({expected_locations})."
            )

        self.kp = self._file_logon(path=resolved_path, password=resolved_password)
        self.senhas = self._senhas_dict()

    @staticmethod
    def _file_logon(path: str, password: str) -> PyKeePass:
        return PyKeePass(path, password)

    def _find_clients(self):
        groups = self.kp.find_groups_by_name("Clientes")
        if not groups:
            raise KeepassConfigurationError(
                'O grupo "Clientes" não foi encontrado no banco KeePass configurado.'
            )
        return groups[0].entries

    def _senhas_dict(self) -> dict[str, str | None]:
        return {entry.title: entry.password for entry in self._find_clients()}


if __name__ == "__main__":
    getter = GetterSenhas()
    print(f"KeePass carregado com sucesso: {len(getter.senhas)} cadastro(s).")
