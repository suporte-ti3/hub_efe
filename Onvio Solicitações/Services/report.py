from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill


def save_report(path, job):
    wb = Workbook()
    summary = wb.active
    summary.title = "Resumos"
    results = wb.create_sheet("Resultados")
    rows = job["results"]
    successes = sum(row[1] == "OK" for row in rows)
    occurrences = sum(row[1] != "OK" for row in rows)
    elapsed = job.get("elapsed", 0)
    summary_rows = [
        ("Indicador", "Valor"),
        ("Início", job.get("started", "")),
        ("Fim", job.get("finished", "")),
        ("Duração total (s)", elapsed),
        ("Autenticação (s)", job.get("auth", 0)),
        ("Clientes selecionados", job.get("total", len(rows))),
        ("Clientes processados", len(rows)),
        ("Envios com sucesso", successes),
        ("Ocorrências", occurrences),
        ("Não processados", max(0, job.get("total", len(rows)) - len(rows))),
        ("Não cadastrados", len(job.get("missing", []))),
        ("Tempo médio por cliente (s)", elapsed / len(rows) if rows else 0),
        ("Clientes/minuto", len(rows) * 60 / elapsed if elapsed else 0),
    ]
    for item in summary_rows:
        summary.append(item)
        if isinstance(item[1], float):
            summary.cell(summary.max_row, 2).number_format = "0.00"
    for cell in summary[1]:
        cell.fill = PatternFill("solid", fgColor="3A0000")
        cell.font = Font(color="FFFFFF", bold=True)
    summary.column_dimensions["A"].width = 38
    summary.column_dimensions["B"].width = 30
    summary.freeze_panes = "A2"
    results.append(("Cliente", "Status", "Detalhes", "ID do ticket", "Etapa", "Duração (s)"))
    for row in job["results"]:
        results.append(row)
        if row[1] == "OK":
            results.cell(results.max_row, 2).value = "Enviado com sucesso"
        results.cell(results.max_row, 6).number_format = "0.00"
    for item in job["missing"]:
        results.append((item["name"], "NAO_CADASTRADO", item["codigo_dominio"]))
    if job.get("error"):
        results.append(("Execução", "INTERROMPIDA", job["error"]))
    for cell in results[1]:
        cell.fill = PatternFill("solid", fgColor="3A0000")
        cell.font = Font(color="FFFFFF", bold=True)
    for column, width in zip(results.columns, [55, 25, 80, 38, 20, 18]):
        results.column_dimensions[column[0].column_letter].width = width
    for row in results.iter_rows(min_row=2):
        for cell in row:
            if cell.data_type == "f":
                cell.data_type = "s"
        status = row[1]
        status.font = Font(color="166534" if status.value == "Enviado com sucesso" else "B91C1C")
    results.freeze_panes = "A2"
    results.auto_filter.ref = results.dimensions
    try:
        wb.save(path)
    finally:
        wb.close()
