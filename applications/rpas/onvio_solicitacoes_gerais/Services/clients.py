import hashlib
import io
from openpyxl import load_workbook
from ..settings import CLIENTS_FILE

def normalize(value):
    text = str(value if value is not None else "").strip()
    return text[:-2] if text.endswith(".0") else text

def load_clients(path=CLIENTS_FILE):
    raw = path.read_bytes()
    version = hashlib.sha256(raw).hexdigest()
    workbook = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    try:
        rows = iter(workbook.active.values)
        headers = [normalize(v) for v in next(rows, ())]
        required = ("Código da Domínio", "Razão Social", "CNPJ/CPF", "Client ID")
        if any(headers.count(key) != 1 for key in required):
            raise ValueError("Cabeçalhos obrigatórios ausentes ou duplicados na base oficial.")
        indices = [headers.index(key) for key in required]
        clients, seen = [], set()
        for row in rows:
            if not any(v is not None and str(v).strip() for v in row):
                continue
            code, name, cnpj, client_id = [normalize(row[i]) if i < len(row) else "" for i in indices]
            if not code or not name or code in seen:
                raise ValueError("Base oficial contém código ausente, duplicado ou razão social vazia.")
            seen.add(code)
            clients.append(dict(codigo_dominio=code, company_name=name, name=name, cnpj=cnpj, onvio_id=client_id))
        if not clients:
            raise ValueError("Base oficial vazia.")
        return clients, version
    finally:
        workbook.close()

def import_selection(path, clients):
    lookup = {c["codigo_dominio"]: c for c in clients}
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        rows = iter(workbook.active.values)
        if tuple(next(rows, ())[:2]) != ("Código da Domínio", "Razão Social"):
            raise ValueError("A1 deve ser Código da Domínio e B1 Razão Social.")
        found, missing, seen = [], [], set()
        for row in rows:
            code = normalize(row[0]) if row else ""
            if not code or code in seen:
                continue
            seen.add(code)
            if code in lookup:
                found.append(code)
            else:
                missing.append(dict(codigo_dominio=code, name=normalize(row[1]) if len(row)>1 else ""))
        return found, missing
    finally:
        workbook.close()
