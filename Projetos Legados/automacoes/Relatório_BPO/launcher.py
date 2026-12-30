"""Launcher do Relatório BPO com atualização por manifesto em rede."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from tkinter import Tk, messagebox


DEFAULT_MANIFEST_PATH = r"Z:\Comum\TI\Apps Instalação\Relatorio_BPO\manifest.json"
APP_EXE_NAME = "RelatorioBPO.exe"


def launcher_root() -> Path:
    return Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent


def app_dir() -> Path:
    return launcher_root() / "app"


def app_exe() -> Path:
    return app_dir() / APP_EXE_NAME


def manifest_path() -> Path:
    return Path(os.environ.get("BPO_MANIFEST_PATH", DEFAULT_MANIFEST_PATH))


def read_json(path: Path) -> dict:
    with Path(path).open("r", encoding="utf-8-sig") as file:
        return json.load(file)


def local_version() -> str:
    try:
        return str(read_json(app_dir() / "version.json").get("version", "0.0.0"))
    except Exception:
        return "0.0.0"


def version_tuple(version: str) -> tuple[int, int, int]:
    values = []
    for part in str(version).split(".")[:3]:
        try:
            values.append(int(part))
        except ValueError:
            values.append(0)
    return tuple((values + [0, 0, 0])[:3])


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def safe_extract(zip_path: Path, destination: Path) -> None:
    root = destination.resolve()
    with zipfile.ZipFile(zip_path) as archive:
        for member in archive.infolist():
            target = (destination / member.filename).resolve()
            if root not in target.parents and target != root:
                raise RuntimeError(f"Caminho inválido dentro do ZIP: {member.filename}")
        archive.extractall(destination)


def install_update(manifest: dict) -> None:
    source = Path(str(manifest["zip_path"]))
    if not source.is_file():
        raise FileNotFoundError(f"Pacote não encontrado:\n{source}")

    temp_root = Path(tempfile.mkdtemp(prefix="relatorio_bpo_update_"))
    temp_zip = temp_root / source.name
    staging = temp_root / "app"
    backup = launcher_root() / "app_backup"

    try:
        shutil.copy2(source, temp_zip)
        expected = str(manifest.get("sha256", "")).strip().upper()
        if not expected:
            raise ValueError("O manifesto não possui um SHA-256.")
        actual = sha256_file(temp_zip)
        if actual != expected:
            raise RuntimeError(f"SHA-256 inválido.\nEsperado: {expected}\nEncontrado: {actual}")

        safe_extract(temp_zip, staging)
        if not (staging / APP_EXE_NAME).is_file():
            raise RuntimeError(f"O pacote não contém {APP_EXE_NAME} diretamente na raiz.")

        if backup.exists():
            shutil.rmtree(backup)
        if app_dir().exists():
            app_dir().rename(backup)
        try:
            staging.rename(app_dir())
        except Exception:
            if backup.exists() and not app_dir().exists():
                backup.rename(app_dir())
            raise
        shutil.rmtree(backup, ignore_errors=True)
    finally:
        shutil.rmtree(temp_root, ignore_errors=True)


def open_app() -> None:
    if not app_exe().is_file():
        raise FileNotFoundError(f"Aplicativo não instalado:\n{app_exe()}")
    subprocess.Popen([str(app_exe())], cwd=str(app_dir()))


def changelog_text(manifest: dict) -> str:
    changes = "\n".join(f"• {item}" for item in manifest.get("changelog", []))
    return f"\n\nAlterações:\n{changes}" if changes else ""


def main() -> None:
    root = Tk()
    root.withdraw()
    try:
        path = manifest_path()
        if not path.is_file():
            raise FileNotFoundError(f"Manifesto não encontrado:\n{path}")
        manifest = read_json(path)
        installed = local_version()
        available = str(manifest.get("version", "0.0.0"))

        if version_tuple(available) > version_tuple(installed):
            prompt = (
                f"Nova versão disponível.\n\nInstalada: {installed}\nDisponível: {available}"
                f"{changelog_text(manifest)}\n\nDeseja atualizar agora?"
            )
            mandatory = bool(manifest.get("mandatory", False))
            if mandatory or messagebox.askyesno("Atualização disponível", prompt):
                install_update(manifest)
                messagebox.showinfo("Atualização concluída", f"Versão {available} instalada.")
        open_app()
    except Exception as error:
        if app_exe().is_file():
            if messagebox.askyesno("Falha na atualização", f"{error}\n\nAbrir a versão instalada?"):
                open_app()
        else:
            messagebox.showerror("Relatório BPO", str(error))
    finally:
        root.destroy()


if __name__ == "__main__":
    main()
