"""Seletores nativos e controle de execução."""
from pathlib import Path
from threading import Event, RLock, Thread
import re
import webview
from .main import ProcessadorNFSe, load_clients


class XmlAPI:
    def __init__(self, window):
        self.window = window
        self.lock = RLock()
        self.cancel_event = Event()
        self.paths = {}
        self.clients = {}
        self.job = self.empty_job()
        default = Path(__file__).resolve().parent / "data" / "Empresas.xlsx"
        if default.is_file():
            try:
                self.clients = load_clients(default)
                self.paths["sheet"] = str(default)
            except Exception:
                pass

    @staticmethod
    def empty_job():
        return dict(active=False, finished=False, cancelled=False, total=0, moved=0, errors=0, logs=[])

    def select(self, kind):
        with self.lock:
            if self.job["active"]:
                raise RuntimeError("Processamento em andamento.")
            if kind not in ("sheet", "source", "destination"):
                raise ValueError("Seleção inválida.")
            if kind == "sheet":
                result = self.window.create_file_dialog(webview.OPEN_DIALOG, allow_multiple=False,
                                                        file_types=("Planilhas Excel (*.xlsx)",))
            else:
                result = self.window.create_file_dialog(webview.FOLDER_DIALOG)
            if result:
                path = str(result[0])
                if kind == "sheet":
                    clients = load_clients(path)
                    self.clients = clients
                self.paths[kind] = path
            return self.metadata()

    def metadata(self):
        with self.lock:
            return dict(paths=dict(self.paths), count=len(self.clients))

    def status(self):
        with self.lock:
            return dict(self.job, logs=list(self.job["logs"]))

    def cancel(self):
        self.cancel_event.set()
        return self.status()

    def start(self, competence):
        with self.lock:
            if self.job["active"]:
                raise RuntimeError("Processamento em andamento.")
            if not re.fullmatch(r"(0[1-9]|1[0-2])/(20[0-9]{2}|2100)", competence):
                raise ValueError("Informe MM/AAAA.")
            if not self.clients or not all(k in self.paths for k in ("sheet", "source", "destination")):
                raise ValueError("Selecione a planilha, origem e destino.")
            source, destination = (Path(self.paths[k]).resolve(strict=True) for k in ("source", "destination"))
            if not source.is_dir() or not destination.is_dir() or source == destination:
                raise ValueError("Origem e destino devem ser diretórios diferentes.")
            self.cancel_event.clear()
            self.job = self.empty_job()
            self.job["active"] = True
            Thread(target=self._run, args=(source, destination, competence.replace("/", ""), dict(self.clients)), daemon=False).start()
            return self.status()

    def _run(self, source, destination, competence, clients):
        def update(total=None, moved=0, errors=0, message=None):
            with self.lock:
                if total is not None:
                    self.job["total"] = total
                self.job["moved"] += moved
                self.job["errors"] += errors
                if message:
                    self.job["logs"].append(message)
        try:
            ProcessadorNFSe().executar(source, destination, competence, clients, self.cancel_event, update)
        except Exception as error:
            update(errors=1, message="Processamento interrompido: " + str(error))
        finally:
            with self.lock:
                self.job["active"] = False
                self.job["finished"] = True
                self.job["cancelled"] = self.cancel_event.is_set()
