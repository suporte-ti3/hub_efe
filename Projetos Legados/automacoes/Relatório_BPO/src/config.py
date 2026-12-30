import os
import sys
from pathlib import Path
from dotenv import load_dotenv


if getattr(sys, "frozen", False):
    # Layout de produção: Launcher.exe, .env e app\RelatorioBPO.exe.
    caminho_env = Path(sys.executable).resolve().parent.parent / ".env"
else:
    caminho_env = Path(__file__).resolve().parents[1] / ".env"

load_dotenv(caminho_env)

#enviroment viriables
OMIE_APP_KEY = os.getenv("OMIE_APP_KEY")
OMIE_APP_SECRET = os.getenv("OMIE_APP_SECRET")

#request configs
OMIE_BASE_URL = "https://app.omie.com.br/api/v1/"
OMIE_TIMEOUT = 30
OMIE_REGISTROS_POR_PAGINA = 100
OMIE_INTERVALO_ENTRE_REQUISICOES = 0.30
OMIE_MAX_RETRIES = 3
OMIE_CACHE_TTL = 60
