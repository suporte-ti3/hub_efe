from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from tkinter import Tk, messagebox


MANIFEST_PATH = r"Z:\Comum\TI\Apps Instalação\RPA_ST\manifest.json"
APP_EXE_NAME = "RPA_ST.exe"
APP_TITLE = "RPA Tributário - Econet"


def app_root() -> Path:
    return Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent


def app_dir() -> Path:
    return app_root() / "app"


def app_exe() -> Path:
    return app_dir() / APP_EXE_NAME


def read_json(path: str | Path) -> dict:
    arquivo = Path(path)
    if not arquivo.is_file():
        raise FileNotFoundError(f"Arquivo JSON não encontrado:\n{arquivo}")
    with arquivo.open("r", encoding="utf-8-sig") as stream:
        return json.load(stream)


def get_local_version() -> str:
    try:
        return str(read_json(app_dir() / "version.json").get("version", "0.0.0"))
    except Exception:
        return "0.0.0"


def get_remote_manifest() -> dict:
    manifesto = Path(MANIFEST_PATH)
    if not manifesto.is_file():
        raise FileNotFoundError(
            f"Manifesto não encontrado:\n{manifesto}\n\nVerifique a conexão com a rede e a unidade Z:."
        )
    dados = read_json(manifesto)
    for chave in ("version", "zip_path", "sha256"):
        if not dados.get(chave):
            raise KeyError(f"Chave obrigatória ausente no manifest.json: {chave}")
    return dados


def version_tuple(version: str) -> tuple[int, int, int]:
    numeros = []
    for parte in str(version).split("."):
        try:
            numeros.append(int(parte))
        except ValueError:
            numeros.append(0)
    return tuple((numeros + [0, 0, 0])[:3])


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for bloco in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(bloco)
    return digest.hexdigest().upper()


def atualizar_app(manifest: dict):
    origem = Path(manifest["zip_path"])
    if not origem.is_file():
        raise FileNotFoundError(f"Pacote de atualização não encontrado:\n{origem}")

    pasta_temp = Path(tempfile.mkdtemp(prefix="rpa_st_update_"))
    zip_temp = pasta_temp / origem.name
    destino = app_dir()
    backup = app_root() / "app_backup"
    try:
        shutil.copy2(origem, zip_temp)
        encontrado = sha256_file(zip_temp)
        esperado = str(manifest["sha256"]).upper().strip()
        if encontrado != esperado:
            raise RuntimeError(f"SHA-256 não confere.\n\nEsperado: {esperado}\nEncontrado: {encontrado}")

        with zipfile.ZipFile(zip_temp, "r") as pacote:
            nomes = {Path(n).as_posix().rstrip("/") for n in pacote.namelist()}
            if APP_EXE_NAME not in nomes or "version.json" not in nomes:
                raise RuntimeError(f"O ZIP deve conter {APP_EXE_NAME} e version.json diretamente na raiz.")

        if backup.exists():
            shutil.rmtree(backup, ignore_errors=True)
        if destino.exists():
            destino.rename(backup)
        try:
            destino.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(zip_temp, "r") as pacote:
                pacote.extractall(destino)
            if not app_exe().is_file():
                raise RuntimeError(f"Executável não encontrado após a atualização:\n{app_exe()}")
            shutil.rmtree(backup, ignore_errors=True)
        except Exception:
            if destino.exists():
                shutil.rmtree(destino, ignore_errors=True)
            if backup.exists():
                backup.rename(destino)
            raise
    finally:
        shutil.rmtree(pasta_temp, ignore_errors=True)


def abrir_app():
    if not app_exe().is_file():
        messagebox.showerror(APP_TITLE, "Aplicativo ainda não está instalado. Conecte-se à rede e tente novamente.")
        return
    subprocess.Popen([str(app_exe())], cwd=str(app_dir()))


def texto_changelog(manifest: dict) -> str:
    itens = manifest.get("changelog", [])
    return "" if not itens else "\nAlterações:\n" + "\n".join(f"- {item}" for item in itens)


def main():
    root = Tk()
    root.withdraw()
    try:
        local = get_local_version()
        manifest = get_remote_manifest()
        remoto = str(manifest["version"])
        precisa = version_tuple(remoto) > version_tuple(local) or not app_exe().is_file()
        if precisa:
            obrigatoria = bool(manifest.get("mandatory", False)) or not app_exe().is_file()
            mensagem = (
                f"Versão instalada: {local}\nVersão disponível: {remoto}"
                f"{texto_changelog(manifest)}\n\nDeseja atualizar agora?"
            )
            if obrigatoria or messagebox.askyesno("Atualização disponível", mensagem):
                atualizar_app(manifest)
                messagebox.showinfo("Atualização concluída", f"Versão {remoto} instalada com sucesso.")
        abrir_app()
    except Exception as erro:
        if app_exe().is_file():
            if messagebox.askyesno(
                "Falha ao verificar atualização",
                f"Não foi possível verificar ou aplicar a atualização.\n\n{erro}\n\nAbrir a versão instalada?",
            ):
                abrir_app()
        else:
            messagebox.showerror(APP_TITLE, f"Não foi possível instalar o aplicativo.\n\n{erro}")
    finally:
        root.destroy()


if __name__ == "__main__":
    main()
