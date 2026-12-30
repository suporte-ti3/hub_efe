"""Catálogo central dos modelos de conversão disponíveis."""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pdfplumber


@dataclass(frozen=True)
class ModelDefinition:
    identifier: str
    display_name: str
    converter: str


MODELS = (
    ModelDefinition("bradesco_pf", "Bradesco - Pessoa Física", "convert_bradesco"),
    ModelDefinition("relatorio_haver", "Relatório Haver", "convert_relatorio_haver"),
    ModelDefinition("trustee", "Trustee - Extrato Analítico", "convert_trustee"),
    ModelDefinition("mercado_pago", "Mercado Pago - Conta", "convert_mercado_pago"),
    ModelDefinition("caixa_corrente", "Caixa - Conta Corrente", "convert_caixa_corrente"),
)

MODEL_NAMES = [model.display_name for model in MODELS]


def model_identifier(display_name: str) -> str:
    for model in MODELS:
        if model.display_name == display_name:
            return model.identifier
    raise ValueError(f"Modelo não reconhecido: {display_name}")


def _ofx_text(value: str) -> str:
    value = value.replace("&", " E ").replace("<", "").replace(">", "")
    return " ".join(value.split())


def _money(value: str) -> float:
    value = value.replace("R$", "").replace(" ", "").strip()
    return float(value.replace(".", "").replace(",", "."))


def _ofx_date(value: str) -> str:
    return datetime.strptime(value, "%d.%m.%Y").strftime("%Y%m%d")


def _bradesco_memo(value: str) -> str:
    """Troca datas DD/MM por DD MM nos históricos do Bradesco."""
    return re.sub(r"\b(\d{2})/(\d{2})\b", r"\1 \2", value)


def _build_bank_ofx(
    transactions: list[dict], bank_name: str, bank_id: str, branch_id: str,
    account_id: str, balance: float,
) -> str:
    if not transactions:
        raise ValueError("Nenhum lançamento foi encontrado.")
    dates = [transaction["date"] for transaction in transactions]
    start, end = min(dates) + "000000", max(dates) + "235959"
    parts = [
        "OFXHEADER:100\nDATA:OFXSGML\nVERSION:102\nSECURITY:NONE\nENCODING:USASCII\n"
        "CHARSET:1252\nCOMPRESSION:NONE\nOLDFILEUID:NONE\nNEWFILEUID:NONE\n\n",
        f"<OFX>\n<SIGNONMSGSRSV1>\n<SONRS>\n<STATUS>\n<CODE>0</CODE>\n"
        f"<SEVERITY>INFO</SEVERITY>\n</STATUS>\n<DTSERVER>{end}</DTSERVER>\n"
        f"<LANGUAGE>POR</LANGUAGE>\n<FI>\n<ORG>{_ofx_text(bank_name)}</ORG>\n"
        f"<FID>{bank_id}</FID>\n</FI>\n</SONRS>\n</SIGNONMSGSRSV1>\n"
        f"<BANKMSGSRSV1>\n<STMTTRNRS>\n<TRNUID>1</TRNUID>\n<STATUS>\n"
        f"<CODE>0</CODE>\n<SEVERITY>INFO</SEVERITY>\n</STATUS>\n<STMTRS>\n"
        f"<CURDEF>BRL</CURDEF>\n<BANKACCTFROM>\n<BANKID>{bank_id}</BANKID>\n"
        f"<BRANCHID>{branch_id}</BRANCHID>\n<ACCTID>{_ofx_text(account_id)}</ACCTID>\n"
        f"<ACCTTYPE>CHECKING</ACCTTYPE>\n</BANKACCTFROM>\n<BANKTRANLIST>\n"
        f"<DTSTART>{start}</DTSTART>\n<DTEND>{end}</DTEND>\n",
    ]
    for transaction in transactions:
        parts.append(
            f"<STMTTRN>\n<TRNTYPE>{transaction['type']}</TRNTYPE>\n"
            f"<DTPOSTED>{transaction['date']}120000</DTPOSTED>\n"
            f"<TRNAMT>{transaction['amount']:.2f}</TRNAMT>\n"
            f"<FITID>{_ofx_text(transaction['fitid'])}</FITID>\n"
            f"<CHECKNUM>{_ofx_text(transaction['document'])}</CHECKNUM>\n"
            f"<MEMO>{_ofx_text(transaction['memo'])}</MEMO>\n</STMTTRN>\n"
        )
    parts.append(
        f"</BANKTRANLIST>\n<LEDGERBAL>\n<BALAMT>{balance:.2f}</BALAMT>\n"
        f"<DTASOF>{end}</DTASOF>\n</LEDGERBAL>\n</STMTRS>\n</STMTTRNRS>\n"
        "</BANKMSGSRSV1>\n</OFX>\n"
    )
    return "".join(parts)


def convert_bradesco(pdf_file: str | Path, output_file: str | Path) -> None:
    """Converte o extrato Bradesco, usando a cor para distinguir crédito e débito."""
    pdf_file, output_file = Path(pdf_file), Path(output_file)
    texts, value_colors = [], []
    with pdfplumber.open(pdf_file) as pdf:
        if not pdf.pages:
            raise ValueError("O PDF não possui páginas.")
        first_text = pdf.pages[0].extract_text() or ""
        if "Bradesco" not in first_text:
            raise ValueError("O PDF não parece ser um extrato Bradesco.")
        account_match = re.search(
            r"Agência:\s*(\d+)\s*\|\s*Conta:\s*([\d.-]+)", first_text
        )
        if not account_match:
            raise ValueError("Não foi possível identificar agência e conta.")
        branch = account_match.group(1)
        account = account_match.group(2).replace(".", "").replace("-", "")
        for page in pdf.pages:
            texts.append(page.extract_text() or "")
            words = page.extract_words(extra_attrs=["non_stroking_color"])
            for word in words:
                if 380 <= word["x0"] <= 500 and re.fullmatch(r"[\d.]+,\d{2}", word["text"]):
                    same_line = [
                        other["text"] for other in words
                        if abs(other["top"] - word["top"]) < 1
                    ]
                    if "Total" not in same_line and "COD." not in same_line and "LANC." not in same_line:
                        value_colors.append(word["non_stroking_color"])

    date_pattern = re.compile(r"(\d{2}/\d{2}/\d{4})")
    end_pattern = re.compile(r"(\d+)\s+([\d.]+,\d{2})\s+([\d.]+,\d{2})$")
    ignored = ("Data Histórico", "Bradesco", "Nome:", "Extrato de:", "Total")
    rows, current_name, color_index, line_index = [], "", 0, 0
    lines = "\n".join(texts).splitlines()
    while line_index < len(lines):
        line = lines[line_index].strip()
        if not line or line.startswith(ignored) or "COD. LANC." in line:
            line_index += 1
            continue
        date_match = date_pattern.match(line)
        date = date_match.group(1) if date_match else None
        if date:
            line = line[len(date):].strip()
        ending = end_pattern.search(line)
        if not ending:
            current_name = line
            line_index += 1
            continue
        document, value_text, balance_text = ending.groups()
        memo = ""
        if line_index + 1 < len(lines):
            following = lines[line_index + 1].strip()
            if (following and not following.startswith(ignored) and "COD. LANC." not in following
                    and not end_pattern.search(following) and not date_pattern.match(following)):
                memo = following
                line_index += 1
        if color_index >= len(value_colors):
            raise ValueError(f"Não foi encontrada a cor do lançamento: {current_name} {memo}")
        color = value_colors[color_index]
        color_index += 1
        if color == (0.0, 0.0, 1.0):
            transaction_type, sign = "CREDIT", 1
        elif color == (1.0, 0.0, 0.0):
            transaction_type, sign = "DEBIT", -1
        else:
            raise ValueError(f"Cor não reconhecida no lançamento {current_name}: {color}")
        rows.append({
            "raw_date": date, "name": current_name.strip(), "memo": _bradesco_memo(memo),
            "document": document, "amount": _money(value_text) * sign,
            "balance": _money(balance_text), "type": transaction_type,
        })
        current_name = ""
        line_index += 1
    if len(rows) != len(value_colors):
        raise ValueError(
            f"Quantidade divergente: {len(rows)} lançamentos e {len(value_colors)} valores."
        )
    previous_date = None
    for row in rows:
        previous_date = row["raw_date"] or previous_date
        row["raw_date"] = previous_date
    if any(not row["raw_date"] for row in rows):
        raise ValueError("Não foi possível determinar todas as datas dos lançamentos.")
    for index, row in enumerate(rows):
        row["date"] = datetime.strptime(row.pop("raw_date"), "%d/%m/%Y").strftime("%Y%m%d")
        row["fitid"] = f"{row['date']}-{index}-{row['document']}"
    output_file.write_text(
        _build_bank_ofx(rows, "BRADESCO", "237", branch, account, rows[-1]["balance"]),
        encoding="cp1252",
    )


def convert_relatorio_haver(pdf_file: str | Path, output_file: str | Path) -> None:
    """Converte o recibo de pagamentos Haver; cada nota vira um crédito."""
    pdf_file, output_file = Path(pdf_file), Path(output_file)
    transactions = []
    payer = "HAVER"
    beneficiary = ""
    declared_total = None

    with pdfplumber.open(pdf_file) as pdf:
        if not pdf.pages:
            raise ValueError("O PDF não possui páginas.")
        full_text = "\n".join(page.extract_text() or "" for page in pdf.pages)
        if "RECIBO DE PAGAMENTO" not in full_text or "PAGAMENTO(S)" not in full_text:
            raise ValueError("O PDF não parece ser um Relatório Haver.")

        names = re.findall(r"Nome/Razao Social\s+(.+)", full_text)
        if names:
            payer = names[0].strip()
        if len(names) > 1:
            beneficiary = names[1].strip()

        row_pattern = re.compile(
            r"^(\d+-\d+)\s+(\d{2}\.\d{2}\.\d{4})\s+([\d.]+,\d{2})\s+"
            r"(\d{2}\.\d{2}\.\d{4})$"
        )
        for line in full_text.splitlines():
            match = row_pattern.match(line.strip())
            if match:
                invoice, _due_date, amount, payment_date = match.groups()
                transactions.append((invoice, payment_date, _money(amount)))
        total_match = re.search(r"TOTAL DOS PAGAMENTOS\s+([\d.]+,\d{2})", full_text)
        if total_match:
            declared_total = _money(total_match.group(1))

    if not transactions:
        raise ValueError("Nenhum pagamento foi encontrado no Relatório Haver.")
    calculated_total = round(sum(item[2] for item in transactions), 2)
    if declared_total is not None and calculated_total != round(declared_total, 2):
        raise ValueError(
            f"Total dos pagamentos divergente: tabela R$ {calculated_total:.2f}, "
            f"PDF R$ {declared_total:.2f}."
        )

    dates = [_ofx_date(date) for _, date, _ in transactions]
    start, end = min(dates) + "000000", max(dates) + "235959"
    bank_id, account_id = "000", "RELATORIO-HAVER"
    parts = [
        "OFXHEADER:100\nDATA:OFXSGML\nVERSION:102\nSECURITY:NONE\nENCODING:USASCII\n"
        "CHARSET:1252\nCOMPRESSION:NONE\nOLDFILEUID:NONE\nNEWFILEUID:NONE\n\n",
        f"<OFX>\n<SIGNONMSGSRSV1>\n<SONRS>\n<STATUS>\n<CODE>0</CODE>\n<SEVERITY>INFO</SEVERITY>\n"
        f"</STATUS>\n<DTSERVER>{end}</DTSERVER>\n<LANGUAGE>POR</LANGUAGE>\n<FI>\n<ORG>HAVER</ORG>\n<FID>{bank_id}</FID>\n"
        f"</FI>\n</SONRS>\n</SIGNONMSGSRSV1>\n<BANKMSGSRSV1>\n<STMTTRNRS>\n"
        f"<TRNUID>1</TRNUID>\n<STATUS>\n<CODE>0</CODE>\n<SEVERITY>INFO</SEVERITY>\n</STATUS>\n<STMTRS>\n"
        f"<CURDEF>BRL</CURDEF>\n<BANKACCTFROM>\n<BANKID>{bank_id}</BANKID>\n<BRANCHID>0000</BRANCHID>\n"
        f"<ACCTID>{account_id}</ACCTID>\n<ACCTTYPE>CHECKING</ACCTTYPE>\n</BANKACCTFROM>\n<BANKTRANLIST>\n"
        f"<DTSTART>{start}</DTSTART>\n<DTEND>{end}</DTEND>\n",
    ]
    safe_payer, safe_beneficiary = _ofx_text(payer), _ofx_text(beneficiary)
    for index, (invoice, payment_date, amount) in enumerate(transactions):
        date = _ofx_date(payment_date)
        parts.append(
            f"<STMTTRN>\n"
            f"<TRNTYPE>CREDIT</TRNTYPE>\n"
            f"<DTPOSTED>{date}120000</DTPOSTED>\n"
            f"<TRNAMT>{amount:.2f}</TRNAMT>\n"
            f"<FITID>HAVER-{date}-{invoice}-{index}</FITID>\n<CHECKNUM>{invoice}</CHECKNUM>\n"
            f"<MEMO>NF {invoice} - {safe_beneficiary}</MEMO>\n"
            f"</STMTTRN>\n"
        )
    # Este documento é um recibo de pagamentos, não um extrato bancário.
    # O total calculado serve somente para conferir as transações e não deve
    # ser informado como saldo final (LEDGERBAL/BALAMT).
    parts.append(
        "</BANKTRANLIST>\n</STMTRS>\n</STMTTRNRS>\n</BANKMSGSRSV1>\n</OFX>\n"
    )
    output_file.write_text("".join(parts), encoding="cp1252")


def convert_trustee(pdf_file: str | Path, output_file: str | Path) -> None:
    """Converte o extrato analítico de movimentações da Trustee."""
    pdf_file, output_file = Path(pdf_file), Path(output_file)
    with pdfplumber.open(pdf_file) as pdf:
        if not pdf.pages:
            raise ValueError("O PDF não possui páginas.")
        full_text = "\n".join(page.extract_text() or "" for page in pdf.pages)

    required = ("Extrato Analítico", "Descrição", "C/D", "Valor", "Saldo")
    if not all(item.casefold() in full_text.casefold() for item in required):
        raise ValueError("O PDF não parece ser um extrato analítico Trustee.")

    account_match = re.search(r"Cedente:\s*(.+?)\s+Extrato Analítico", full_text, re.I)
    account = account_match.group(1).strip() if account_match else "CONTA-TRUSTEE"
    row_pattern = re.compile(
        r"^(\d{2}/\d{2}/\d{4})\s+(.+?)\s+([+-])\s+"
        r"([\d.]+,\d{2})\s+(-?[\d.]+,\d{2})$"
    )
    transactions = []
    for line in full_text.splitlines():
        match = row_pattern.match(" ".join(line.split()))
        if not match:
            continue
        date_text, description, direction, amount_text, balance_text = match.groups()
        if description.casefold() == "saldo anterior":
            continue
        amount = _money(amount_text) * (1 if direction == "+" else -1)
        date = datetime.strptime(date_text, "%d/%m/%Y").strftime("%Y%m%d")
        transactions.append({
            "date": date,
            "name": description,
            "memo": description,
            "document": str(len(transactions) + 1),
            "amount": amount,
            "balance": _money(balance_text),
            "type": "CREDIT" if amount >= 0 else "DEBIT",
            "fitid": f"TRUSTEE-{date}-{len(transactions)}",
        })

    if not transactions:
        raise ValueError("Nenhum lançamento foi encontrado no extrato Trustee.")
    output_file.write_text(
        _build_bank_ofx(
            transactions, "TRUSTEE", "000", "0000", account,
            transactions[-1]["balance"],
        ),
        encoding="cp1252",
    )


def _table_rows(page) -> list[list[str]]:
    """Extrai e normaliza as linhas das tabelas de uma página."""
    rows = []
    for table in page.extract_tables():
        for row in table or []:
            rows.append([" ".join((cell or "").split()) for cell in row])
    return rows


def _mercado_pago_text_rows(text: str) -> list[list[str]]:
    """Lê as linhas do Mercado Pago quando o PDF não expõe uma tabela."""
    row_pattern = re.compile(
        r"^(.*?)\b(\d{2}[-/]\d{2}[-/]\d{4})\s+(?:(.*?)\s+)?"
        r"(\d{10,14})\s+R\$\s*(-?[\d.]+,\d{2})\s+"
        r"R\$\s*(-?[\d.]+,\d{2})$"
    )
    rows = []
    pending_description = []
    for raw_line in text.splitlines():
        line = " ".join(raw_line.split())
        match = row_pattern.match(line)
        if not match:
            if (line and not re.search(r"Data|Descri|opera|Valor|Saldo", line, re.I)
                    and not re.fullmatch(r"\d+/\d+", line)):
                pending_description.append(line)
            continue
        prefix, date_text, description, operation_id, value, balance = match.groups()
        # Em algumas linhas o PDF posiciona o início da descrição antes da data.
        description = " ".join(part for part in (prefix, description) if part).strip()
        if not description:
            description = " ".join(pending_description[-3:]).strip()
        description = description or "Movimentação Mercado Pago"
        rows.append([date_text, description, operation_id, value, balance])
        pending_description = []
    return rows


def _mercado_pago_positioned_rows(page) -> list[list[str]]:
    """Associa cada descrição à sua linha usando as divisões visuais do PDF."""
    words = page.extract_words(use_text_flow=False, keep_blank_chars=False)
    separators = sorted({
        round(edge["top"], 1)
        for edge in page.edges
        if edge.get("orientation") == "h"
        and edge.get("x0", 0) <= 83
        and edge.get("x1", 0) >= 191
    })
    rows = []
    date_words = [
        word for word in words
        if word["x0"] < 83
        and re.fullmatch(r"\d{2}[-/]\d{2}[-/]\d{4}", word["text"])
    ]
    for date_word in date_words:
        anchor = date_word["top"]
        top = max((value for value in separators if value < anchor), default=anchor - 30)
        bottom = min((value for value in separators if value > anchor), default=anchor + 30)
        same_line = [word for word in words if abs(word["top"] - anchor) < 2]
        operation = next(
            (word["text"] for word in same_line
             if 190 <= word["x0"] < 266 and re.fullmatch(r"\d{10,14}", word["text"])),
            None,
        )
        amount = next(
            (word["text"] for word in same_line
             if 265 <= word["x0"] < 338 and re.fullmatch(r"-?[\d.]+,\d{2}", word["text"])),
            None,
        )
        balance = next(
            (word["text"] for word in same_line
             if word["x0"] >= 338 and re.fullmatch(r"-?[\d.]+,\d{2}", word["text"])),
            None,
        )
        if not all((operation, amount, balance)):
            continue

        description_words = [
            word for word in words
            if top < word["top"] < bottom and 82 <= word["x0"] < 192
        ]
        description_words.sort(key=lambda word: (round(word["top"] / 3), word["x0"]))
        description = " ".join(word["text"] for word in description_words).strip()
        rows.append([
            date_word["text"], description or "Movimentação Mercado Pago",
            operation, amount, balance,
        ])
    return rows


def _mercado_pago_trailing_description(page) -> str:
    """Captura uma descrição que começa após a última linha da página."""
    words = page.extract_words(use_text_flow=False, keep_blank_chars=False)
    dates = [
        word for word in words
        if word["x0"] < 83
        and re.fullmatch(r"\d{2}[-/]\d{2}[-/]\d{4}", word["text"])
    ]
    separators = sorted({
        edge["top"] for edge in page.edges
        if edge.get("orientation") == "h"
        and edge.get("x0", 0) <= 83 and edge.get("x1", 0) >= 191
    })
    if not dates:
        return ""
    last_anchor = max(word["top"] for word in dates)
    last_bottom = min(
        (value for value in separators if value > last_anchor),
        default=page.height,
    )
    trailing = [
        word for word in words
        if word["top"] > last_bottom and 82 <= word["x0"] < 192
        and word["top"] < page.height - 25
    ]
    trailing.sort(key=lambda word: (round(word["top"] / 3), word["x0"]))
    return " ".join(word["text"] for word in trailing).strip()


def convert_mercado_pago(pdf_file: str | Path, output_file: str | Path) -> None:
    """Converte o extrato de conta emitido pelo Mercado Pago."""
    pdf_file, output_file = Path(pdf_file), Path(output_file)
    transactions = []
    account = "CONTA-MERCADO-PAGO"
    branch = "0001"
    final_balance = None

    with pdfplumber.open(pdf_file, password="") as pdf:
        if not pdf.pages:
            raise ValueError("O PDF não possui páginas.")
        full_text = "\n".join(page.extract_text() or "" for page in pdf.pages)
        lowered = full_text.casefold()
        if "mercado pago" not in lowered and "mercadopago.com.br" not in lowered:
            raise ValueError("O PDF não parece ser um extrato do Mercado Pago.")

        account_match = re.search(r"Conta:\s*([\d.-]+)", full_text, re.I)
        branch_match = re.search(r"Ag[eê]ncia:\s*([\d.-]+)", full_text, re.I)
        if account_match:
            account = re.sub(r"\D", "", account_match.group(1))
        if branch_match:
            branch = re.sub(r"\D", "", branch_match.group(1))

        carried_description = ""
        for page in pdf.pages:
            page_text = page.extract_text() or ""
            rows = _mercado_pago_positioned_rows(page)
            if not rows:
                rows = _table_rows(page) or _mercado_pago_text_rows(page_text)
            if rows and carried_description:
                rows[0][1] = f"{carried_description} {rows[0][1]}".strip()
            carried_description = _mercado_pago_trailing_description(page)
            for row in rows:
                if len(row) < 5 or not re.fullmatch(r"\d{2}[-/]\d{2}[-/]\d{4}", row[0]):
                    continue
                date_text, description, operation_id, value_text, balance_text = row[:5]
                try:
                    amount = _money(value_text)
                    balance = _money(balance_text)
                except ValueError:
                    continue
                date = datetime.strptime(date_text.replace("/", "-"), "%d-%m-%Y").strftime("%Y%m%d")
                operation_id = operation_id.strip() or str(len(transactions) + 1)
                transactions.append({
                    "date": date,
                    "memo": description,
                    "document": operation_id,
                    "amount": amount,
                    "balance": balance,
                    "type": "CREDIT" if amount >= 0 else "DEBIT",
                    "fitid": f"MP-{date}-{operation_id}",
                })
                final_balance = balance

    if not transactions:
        raise ValueError("Nenhum lançamento foi encontrado no extrato Mercado Pago.")
    output_file.write_text(
        _build_bank_ofx(
            transactions, "MERCADO PAGO", "323", branch, account,
            final_balance if final_balance is not None else 0.0,
        ),
        encoding="cp1252",
    )


def _caixa_positioned_rows(page) -> list[list[str]]:
    """Extrai as linhas do extrato Caixa pelas colunas e posições no PDF."""
    words = page.extract_words(use_text_flow=False, keep_blank_chars=False)
    dates = [
        word for word in words
        if word["x0"] < 120 and re.fullmatch(r"\d{2}/\d{2}/\d{4}", word["text"])
    ]
    header_bottoms = [
        rect["bottom"] for rect in page.rects
        if 206 <= rect["x0"] <= 208 and 305 <= rect["width"] <= 308
        and rect["height"] >= 20
    ]
    rows = []
    for index, date_word in enumerate(dates):
        anchor = date_word["top"]
        top = (
            (dates[index - 1]["top"] + anchor) / 2
            if index else max((bottom for bottom in header_bottoms if bottom < anchor), default=0)
        )
        bottom = (
            (anchor + dates[index + 1]["top"]) / 2
            if index + 1 < len(dates) else page.height - 60
        )
        same_line = [word for word in words if abs(word["top"] - (anchor + 5.25)) < 2]
        document = next(
            (word["text"] for word in same_line
             if 145 <= word["x0"] < 207 and re.fullmatch(r"\d{6}", word["text"])),
            None,
        )
        amount = "".join(
            word["text"] for word in sorted(same_line, key=lambda word: word["x0"])
            if 513 <= word["x0"] < 607
        )
        balance = "".join(
            word["text"] for word in sorted(same_line, key=lambda word: word["x0"])
            if word["x0"] >= 606
        )
        if not document or not amount:
            continue
        description_words = [
            word for word in words
            if top < word["top"] < bottom and 207 <= word["x0"] < 514
            and word["text"].casefold() not in {"histórico", "hist?rico"}
        ]
        description_words.sort(key=lambda word: (round(word["top"] / 3), word["x0"]))
        description = " ".join(word["text"] for word in description_words).strip()
        rows.append([date_word["text"], document, amount, balance, description])
    return rows


def convert_caixa_corrente(pdf_file: str | Path, output_file: str | Path) -> None:
    """Converte o extrato de conta corrente emitido pela Caixa Econômica Federal."""
    pdf_file, output_file = Path(pdf_file), Path(output_file)
    transactions = []
    branch, account = "0000", "CONTA-CAIXA"

    with pdfplumber.open(pdf_file) as pdf:
        if not pdf.pages:
            raise ValueError("O PDF não possui páginas.")
        full_text = "\n".join(page.extract_text() or "" for page in pdf.pages)
        if "Extrato no per" not in full_text or "Ag" not in full_text:
            raise ValueError("O PDF não parece ser um extrato de conta corrente da Caixa.")

        account_match = re.search(
            r"Ag.ncia:\s*(\d+)\s+Conta:\s*([\d-]+)", full_text, re.I
        )
        if account_match:
            branch = account_match.group(1)
            account = re.sub(r"\D", "", account_match.group(2))

        for page in pdf.pages:
            for date_text, document, amount_text, balance_text, description in _caixa_positioned_rows(page):
                amount = _money(amount_text)
                date = datetime.strptime(date_text, "%d/%m/%Y").strftime("%Y%m%d")
                transactions.append({
                    "date": date,
                    "name": description,
                    "memo": description or "Movimentação Caixa",
                    "document": document,
                    "amount": amount,
                    "balance": _money(re.sub(r"[CD]$", "", balance_text)),
                    "type": "CREDIT" if amount >= 0 else "DEBIT",
                    "fitid": f"CEF-{date}-{document}-{len(transactions)}",
                })

    if not transactions:
        raise ValueError("Nenhum lançamento foi encontrado no extrato da Caixa.")
    output_file.write_text(
        _build_bank_ofx(
            transactions, "CAIXA ECONOMICA FEDERAL", "104", branch, account,
            transactions[-1]["balance"],
        ),
        encoding="cp1252",
    )


def convert_model(model_name: str, pdf_file: str | Path, output_file: str | Path) -> None:
    model = next((item for item in MODELS if item.display_name == model_name), None)
    if model is None:
        raise ValueError(f"Modelo não reconhecido: {model_name}")
    globals()[model.converter](pdf_file, output_file)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("Uso: Models.py <modelo> <entrada.pdf> <saida.ofx>")
    convert_model(sys.argv[1], sys.argv[2], sys.argv[3])
