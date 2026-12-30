"""Cache MSAL protegido pelo DPAPI do usuário Windows."""
import os
from pathlib import Path
from msal_extensions import FilePersistenceWithDataProtection, PersistedTokenCache

def create_cache():
    """Nunca utiliza arquivo de tokens em texto puro."""
    if os.name != "nt":
        raise OSError("Cache protegido disponível somente no Windows.")
    directory = Path(os.environ["LOCALAPPDATA"]) / "Hub EFE" / "auth"
    directory.mkdir(parents=True, exist_ok=True)
    return PersistedTokenCache(
        FilePersistenceWithDataProtection(str(directory / "tokens.bin"))
    )
