"""
Ponto de entrada do projeto.

Execute com:
    python main.py
"""

import sys
from pathlib import Path


# Garante que a pasta onde está o main.py entre no path de imports.
# Isso ajuda tanto rodando em Python puro quanto empacotado no PyInstaller.
BASE_DIR = Path(__file__).resolve().parent

if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))


from interface import main


if __name__ == "__main__":
    main()