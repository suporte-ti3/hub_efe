"""Inicializador local: instala versões imutáveis e valida SHA-256."""
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path
from settings import DISTRIBUTION

def run():
    root = Path(os.environ["LOCALAPPDATA"]) / "EFE" / "OnvioSolicitacoes"
    root.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((DISTRIBUTION / "manifest.json").read_text(encoding="utf-8-sig"))
    version = manifest["version"]
    if not isinstance(version, str) or not all(p.isdigit() for p in version.split(".")) or len(version.split(".")) != 3:
        raise ValueError("Versão inválida.")
    target = root / version
    exe = target / "OnvioSolicitacoes.exe"
    if not exe.is_file():
        with tempfile.TemporaryDirectory(dir=root) as temp:
            temp = Path(temp)
            archive = temp / "package.zip"
            shutil.copyfile(DISTRIBUTION / "Versoes" / (version + ".zip"), archive)
            if hashlib.sha256(archive.read_bytes()).hexdigest() != manifest["sha256"].lower():
                raise ValueError("Pacote corrompido.")
            stage = temp / "app"
            stage.mkdir()
            with zipfile.ZipFile(archive) as package:
                for item in package.infolist():
                    if not (stage / item.filename).resolve().is_relative_to(stage.resolve()):
                        raise ValueError("Caminho inválido no pacote.")
                package.extractall(stage)
            if not (stage / exe.name).is_file():
                raise ValueError("Executável ausente.")
            stage.rename(target)
    subprocess.Popen([str(exe)], cwd=target)

if __name__ == "__main__":
    try:
        run()
    except Exception as exc:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, str(exc), "Onvio - Atualização", 0x10)
