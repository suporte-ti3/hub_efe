"""Classificação e movimentação dos documentos tributários."""

import shutil
from pathlib import Path
from openpyxl import load_workbook
from .config import CLIENTS_FILE, DESTINATION

# 1. Regras da versão legada atualizada
RULES = (
    ("DAS - API Integra Contador - Empresa", " ", 7, "GUIAS IMPOSTOS REQUERIMENTOS"),
    ("Declaração Mensal_Recibo DAS - API Integra Contador - Empresa", " ", 9, "GUIAS IMPOSTOS REQUERIMENTOS"),
    ("Anexo", "_", 1, "GUIAS IMPOSTOS REQUERIMENTOS"),
    ("Memória de cálculo", "_", 1, "GUIAS IMPOSTOS REQUERIMENTOS"),
    ("Simples Nacional", "_", 1, "GUIAS IMPOSTOS REQUERIMENTOS"),
    ("Serviços", "_", 1, "NOTAS FISCAIS"),
)


def load_clients():
    """Consulta a base oficial sem modificar a planilha."""
    book = load_workbook(CLIENTS_FILE, read_only=True, data_only=True)
    try:
        rows = iter(book["Ativos"].values if "Ativos" in book.sheetnames else book.active.values)
        headers = list(next(rows, ()))
        for name in ("Código da Domínio", "Pasta"):
            if headers.count(name) != 1:
                raise ValueError("Coluna ausente ou duplicada: " + name)
        c, p = headers.index("Código da Domínio"), headers.index("Pasta")
        clients = {}
        for row in rows:
            if not any(v is not None for v in row):
                continue
            code = str(row[c]).strip().removesuffix(".0")
            if not code.isdigit() or int(code) in clients:
                raise ValueError("Código de cliente inválido ou duplicado: " + code)
            clients[int(code)] = str(row[p] or "").strip()
        if not clients:
            raise ValueError("Base de clientes vazia.")
        return clients
    finally:
        book.close()


# 2. Processamento independente da interface
class Process:
    """Executa a movimentação usando uma base previamente carregada."""

    def __init__(self, source, month, year, clients):
        self.source = Path(source)
        self.month = f"{month:02d}"
        self.year = str(year)
        self.clients = clients

    def run(self, update):
        """Comunica cada resultado ao controlador, sem redirecionar stdout."""
        root = DESTINATION.resolve(strict=True)
        candidates = [(file, rule) for file in self.source.iterdir()
                      if file.is_file() and not file.is_symlink()
                      and file.name.endswith(f"{self.month}{self.year}.pdf")
                      for rule in RULES if file.name.startswith(rule[0])]
        update(total=len(candidates), message=f"{len(candidates)} documentos reconhecidos.")
        for file, (_, separator, position, category) in candidates:
            try:
                code = int(file.name.replace(separator, ",").split(",")[position].strip())
                folder = self.clients.get(code)
                if not folder:
                    raise ValueError("Cliente sem pasta cadastrada: " + str(code))
                client = (root / folder).resolve()
                if root not in client.parents or not client.is_dir():
                    raise ValueError("Pasta de cliente inexistente ou fora da rede autorizada.")
                target = (client / "TRIBUTARIO" / category / self.year /
                          f"{self.month}.{self.year}").resolve()
                if client not in target.parents:
                    raise ValueError("Destino fora da pasta do cliente.")
                target.mkdir(parents=True, exist_ok=True)
                destination = target / file.name
                # Criação exclusiva: nunca sobrescreve documento existente.
                with file.open("rb") as src:
                    with destination.open("xb") as dst:
                        try:
                            shutil.copyfileobj(src, dst)
                            dst.flush()
                            import os
                            os.fsync(dst.fileno())
                        except Exception:
                            dst.close()
                            destination.unlink()
                            raise
                file.unlink()
                update(moved=1, message=f"Movido: {file.name} → {target}")
            except Exception as error:
                update(errors=1, message=f"Ocorrência: {file.name} — {error}")
