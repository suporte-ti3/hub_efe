"""Aplicação desktop: ponte JS/Python, sem Flask ou servidor HTTP."""
import sys
import time
import shutil
import tempfile
import uuid
from datetime import datetime
from pathlib import Path
from threading import Lock, Thread
import webview
from settings import RESOURCE_DIR, CLIENTS_FILE, VERSION, DEPARTMENTS
from Services.clients import load_clients, import_selection
from Services.report import save_report
from main import Process

class DesktopAPI:
    def __init__(self):
        self._lock = Lock()
        self._active = False
        self._job = None
        self._files = {}
        self._temp = tempfile.TemporaryDirectory(prefix="onvio_")
        self._window = None

    def metadata(self):
        return dict(app_version=VERSION, departments=list(DEPARTMENTS))

    def clients(self):
        clients, version = load_clients()
        return dict(clients=clients, version=version, app_version=VERSION, departments=list(DEPARTMENTS))

    def import_clients(self):
        paths = self._window.create_file_dialog(webview.FileDialog.OPEN, file_types=("Excel (*.xlsx;*.xlsm)",))
        if not paths:
            return None
        clients, version = load_clients()
        found, missing = import_selection(paths[0], clients)
        return dict(clients=clients, version=version, found=found, missing=missing)

    def attachments(self):
        with self._lock:
            if self._active:
                raise RuntimeError("Processamento em andamento.")
            paths = self._window.create_file_dialog(webview.FileDialog.OPEN, allow_multiple=True)
            added = []
            for source in paths or ():
                source = Path(source)
                key = uuid.uuid4().hex
                target = Path(self._temp.name) / key / source.name
                target.parent.mkdir()
                shutil.copy2(source, target)
                self._files[key] = target
                added.append(dict(id=key, nome=source.name))
            return added

    def clear_files(self):
        with self._lock:
            if self._active:
                raise RuntimeError("Processamento em andamento.")
            for path in self._files.values():
                shutil.rmtree(path.parent, ignore_errors=True)
            self._files.clear()

    def start(self, data):
        with self._lock:
            if self._active:
                raise RuntimeError("Já existe processamento em andamento.")
            clients, version = load_clients()
            if data.get("version") != version:
                raise ValueError("A base oficial mudou. Atualize a lista e confirme a seleção novamente.")
            lookup = {c["codigo_dominio"]: c for c in clients}
            codes = list(dict.fromkeys(data.get("codes", [])))
            if not codes or any(code not in lookup for code in codes):
                raise ValueError("Seleção de clientes inválida.")
            for key in ("email", "password", "subject", "description"):
                if not isinstance(data.get(key), str) or not data[key].strip():
                    raise ValueError("Preencha todos os campos obrigatórios.")
            department_name = data.get("department")
            if not isinstance(department_name, str) or department_name not in DEPARTMENTS:
                raise ValueError("Selecione o departamento responsável antes de enviar as solicitações.")
            department = DEPARTMENTS[department_name]
            paths = [self._files[key] for key in data.get("files", [])]
            if data.get("with_attachments") and not paths:
                raise ValueError("Selecione os anexos.")
            self._job = dict(status="executando", results=[], missing=data.get("missing", []),
                             base=version, started=datetime.now().isoformat(timespec="seconds"),
                             total=len(codes), done=0, elapsed=0,
                             logs=[dict(level="info", message="Autenticando no Onvio...")])
            self._active = True
            args = dict(email=data["email"], password=data["password"], department=department,
                        subject=data["subject"], description=data["description"],
                        clients=[lookup[code] for code in codes], files=paths, clients_path=CLIENTS_FILE)
            try:
                Thread(target=self._run, args=(args,), daemon=False).start()
            except Exception:
                self._active = False
                raise
            return True

    def _record_result(self, count, row):
        name, status, _, ticket, stage, _ = row
        if status == "OK":
            level, message = "success", f"Solicitação enviada com sucesso para {name}."
        elif status == "RESULTADO_INCERTO":
            level, message = "warning", f"Não foi possível confirmar o envio para {name}. Verifique no Onvio antes de reenviar."
        elif ticket and stage == "anexo":
            level, message = "warning", f"Solicitação criada, mas não foi possível enviar todos os anexos para {name}."
        elif ticket:
            level, message = "warning", f"Solicitação criada, mas não concluída para {name}. Consulte o relatório antes de reenviar."
        elif status == "SEM_ANEXO":
            level, message = "warning", f"Solicitação não enviada para {name}: anexo não encontrado."
        else:
            level, message = "error", f"Erro no envio da solicitação para {name}."
        with self._lock:
            self._job["done"] = count
            self._job["results"].append(row)
            self._job["logs"].append(dict(level=level, message=message))

    def _run(self, args):
        start = time.perf_counter()
        job = self._job
        authenticated = False
        try:
            process = Process(**args)
            authenticated = True
            with self._lock:
                job["auth"] = time.perf_counter()-start
                job["logs"].append(dict(level="success", message="Autenticação realizada com sucesso."))
            process.execute(progress=self._record_result)
            with self._lock:
                successes = sum(row[1] == "OK" for row in job["results"])
                failures = len(job["results"]) - successes
                job["logs"].append(dict(level="info", message=f"Processamento finalizado: {successes} sucesso(s) e {failures} ocorrência(s)."))
                job["status"] = "concluido"
        except Exception as exc:
            with self._lock:
                job.update(status="erro", error=str(exc))
                message = ("Processamento interrompido. Consulte o relatório."
                           if authenticated else "Não foi possível autenticar no Onvio. Verifique seu acesso e consulte o relatório.")
                job["logs"].append(dict(level="error", message=message))
        finally:
            with self._lock:
                job.update(elapsed=time.perf_counter()-start, finished=datetime.now().isoformat(timespec="seconds"))
                self._active = False

    def status(self):
        with self._lock:
            if self._job is None:
                return None
            result = {key: self._job[key] for key in ("status", "done", "total")}
            result["logs"] = list(self._job["logs"])
            if self._active:
                result["status"] = "executando"
            return result

    def report(self):
        with self._lock:
            if self._active or not self._job:
                raise RuntimeError("Relatório indisponível.")
            job = dict(self._job)
        paths = self._window.create_file_dialog(webview.FileDialog.SAVE,
            save_filename="Relatorio_Onvio.xlsx", file_types=("Excel (*.xlsx)",))
        if not paths:
            return False
        path = Path(paths[0])
        save_report(path if path.suffix.lower()==".xlsx" else path.with_suffix(".xlsx"), job)
        return True

    def _can_close(self):
        return not self._active

    def close(self):
        if self._can_close():
            self._window.destroy()
            return True
        return False

def run():
    # PyInstaller --noconsole pode deixar stdout/stderr como None.
    import os
    for stream in ("stdout", "stderr"):
        if getattr(sys, stream) is None:
            setattr(sys, stream, open(os.devnull, "w"))
    api = DesktopAPI()
    window = webview.create_window("Onvio Solicitações Gerais", (RESOURCE_DIR / "Frontend/index.html").as_uri(),
                                   js_api=api, width=850, height=850, min_size=(480, 500))
    api._window = window
    window.events.closing += api._can_close
    try:
        webview.start(gui="edgechromium", http_server=False, debug=False)
    finally:
        api._temp.cleanup()

if __name__ == "__main__":
    run()
