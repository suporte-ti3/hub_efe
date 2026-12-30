from pathlib import Path

from src.ui.app import executar_interface


if __name__ == "__main__":
    executar_interface(Path(__file__).resolve().parent)
