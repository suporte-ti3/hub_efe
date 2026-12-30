"""Controlador desktop: seleção, base e execução em segundo plano."""
from datetime import datetime
from pathlib import Path
from threading import RLock, Thread
import re
import webview
from .config import SOURCE
from .main import Process, load_clients


class DasAPI:
    def __init__(self, window):
        self.window = window
        self.lock = RLock()
        self.clients = {}
        self.updated = None
        self.job = self.empty_job()

    @staticmethod
    def empty_job():
        return dict(active=False, total=0, moved=0, errors=0, logs=[], finished=False)

    def refresh(self):
        with self.lock:
            if self.job["active"]:
                raise RuntimeError("Processamento em andamento.")
            self.clients = {}
            self.updated = None
            self.clients = load_clients()
            self.updated = datetime.now().isoformat()
            return self.metadata()

    def metadata(self):
        with self.lock:
            return dict(count=len(self.clients), updated=self.updated,
                        source=str(SOURCE) if SOURCE.is_dir() else "")

    def select(self):
        result = self.window.create_file_dialog(webview.FOLDER_DIALOG,
                    directory=str(SOURCE) if SOURCE.is_dir() else "")
        return str(result[0]) if result else ""

    def status(self):
        with self.lock:
            return dict(self.job, logs=list(self.job["logs"]))

    def start(self, data):
        with self.lock:
            if self.job["active"]:
                raise RuntimeError("Processamento em andamento.")
            if not self.clients:
                raise ValueError("Atualize a base de clientes.")
            match = re.fullmatch(r"(0[1-9]|1[0-2])/(20[0-9]{2}|2100)", data["competence"])
            if not match:
                raise ValueError("Informe a competência MM/AAAA.")
            source = Path(data["source"])
            if not data["source"] or not source.is_dir():
                raise ValueError("Selecione um diretório válido.")
            process = Process(source, int(match[1]), int(match[2]), dict(self.clients))
            self.job = self.empty_job()
            self.job["active"] = True
            Thread(target=self._run, args=(process,), daemon=False).start()
            return self.status()

    def _run(self, process):
        def update(total=None, moved=0, errors=0, message=""):
            with self.lock:
                if total is not None:
                    self.job["total"] = total
                self.job["moved"] += moved
                self.job["errors"] += errors
                self.job["logs"].append(message)
        try:
            process.run(update)
        except Exception as error:
            update(errors=1, message=f"Processamento interrompido: {error}")
        finally:
            with self.lock:
                self.job["active"] = False
                self.job["finished"] = True
