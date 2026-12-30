"""Organização de NFS-e GISS por tomador e competência."""
import os
import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from datetime import datetime
from openpyxl import load_workbook


def load_clients(path):
    """Lê a aba Empresas, com cabeçalho na quinta linha."""
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        rows = iter(book["Empresas"].values)
        for _ in range(4):
            next(rows)
        headers = list(next(rows))
        keys = ["CNPJ/CPF/CEI/CAEPF", "Apelido", "Código"]
        indices = [headers.index(key) for key in keys]
        clients = {}
        for row in rows:
            doc, name, code = [str(row[j] or "").strip() for j in indices]
            doc = re.sub(r"\D", "", doc)
            if not doc:
                continue
            folder = f"{code}-{name}"
            if doc in clients and clients[doc] != folder:
                raise ValueError("Documento duplicado com destinos diferentes: " + doc)
            if not code or not name or re.search(r'[<>:"/\\|?*]', folder) or folder.endswith((".", " ")):
                raise ValueError("Código ou apelido inválido: " + folder)
            clients[doc] = folder
        if not clients:
            raise ValueError("Planilha sem clientes.")
        return clients
    finally:
        book.close()


class ProcessadorNFSe:
    """Mantém a regra original de destino código-apelido/MMYYYY."""

    def executar(self, source, destination, competence, clients, cancel, update):
        root = Path(destination).resolve(strict=True)
        files = sorted(file for file in Path(source).iterdir()
                       if file.is_file() and not file.is_symlink()
                       and file.name.startswith("consulta_xml") and file.suffix.lower() == ".xml")
        update(total=len(files))
        report = root / ("Relatorio_NFSe_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".txt")
        with report.open("x", encoding="utf-8") as log:
            def record(message, **counts):
                log.write(datetime.now().isoformat(timespec="seconds") + " - " + message + "\n")
                log.flush()
                update(message=message, **counts)
            for file in files:
                if cancel.is_set():
                    record("Processamento cancelado.")
                    break
                try:
                    elem = ET.parse(file).getroot().find(
                        ".//ns:TomadorServico/ns:IdentificacaoTomador/ns:CpfCnpj/ns:Cnpj",
                        {"ns": "http://www.giss.com.br/tipos-v2_04.xsd"})
                    doc = (elem.text or "").strip() if elem is not None else ""
                    if not re.fullmatch(r"\d{14}", doc):
                        raise ValueError("CNPJ do tomador ausente ou inválido.")
                    if doc not in clients:
                        raise ValueError("Cliente não encontrado: " + doc)
                    target = (root / clients[doc] / competence).resolve()
                    if root not in target.parents:
                        raise ValueError("Destino fora da pasta selecionada.")
                    target.mkdir(parents=True, exist_ok=True)
                    output = target / file.name
                    with file.open("rb") as src:
                        with output.open("xb") as dst:
                            try:
                                shutil.copyfileobj(src, dst)
                                dst.flush()
                                os.fsync(dst.fileno())
                            except Exception:
                                dst.close()
                                output.unlink()
                                raise
                    file.unlink()
                    record("Movido: " + str(output), moved=1)
                except Exception as error:
                    record(f"Ocorrência: {file.name} — {error}", errors=1)
            record("Relatório: " + str(report))
