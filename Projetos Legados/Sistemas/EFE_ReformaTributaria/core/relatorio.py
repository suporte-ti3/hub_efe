"""Relatório executivo em PDF (ReportLab)."""

from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from . import scoring

AZUL = colors.HexColor("#0F4C81")
AZUL_CLARO = colors.HexColor("#4F81BD")
CINZA = colors.HexColor("#F5F7FA")


def _estilos():
    s = getSampleStyleSheet()
    s.add(ParagraphStyle("H1EFE", parent=s["Heading1"], textColor=AZUL, fontSize=18, spaceAfter=6))
    s.add(ParagraphStyle("H2EFE", parent=s["Heading2"], textColor=AZUL, fontSize=13, spaceBefore=12, spaceAfter=4))
    s.add(ParagraphStyle("PEFE", parent=s["BodyText"], fontSize=9.5, leading=13, alignment=TA_LEFT))
    return s


def _tabela(dados, larguras=None):
    t = Table(dados, colWidths=larguras, hAlign="LEFT")
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), AZUL),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, CINZA]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D6DEE8")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    return t


def gerar_pdf(empresa, q, s):
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
        title=f"Diagnóstico Simples Nacional 2027 — {empresa.razao_social}",
    )
    st = _estilos()
    e = []

    e.append(Paragraph("EFE Contabilidade", st["H2EFE"]))
    e.append(Paragraph("Diagnóstico Simples Nacional 2027", st["H1EFE"]))
    e.append(Paragraph(f"<b>{empresa.razao_social}</b> — CNPJ {empresa.cnpj or 'não informado'}", st["PEFE"]))
    e.append(Spacer(1, 8))

    e.append(Paragraph("1. Dados da empresa", st["H2EFE"]))
    e.append(
        _tabela(
            [
                ["Campo", "Informação"],
                ["Nome fantasia", empresa.nome_fantasia or "—"],
                ["Segmento", empresa.segmento or "—"],
                ["Regime atual", empresa.get_regime_atual_display() if empresa.regime_atual else "—"],
                ["Enquadramento", empresa.enquadramento or "—"],
                ["Cidade/UF", f"{empresa.cidade or '—'}/{empresa.estado or '—'}"],
                ["Responsável", empresa.responsavel or "—"],
                ["RBT12", scoring.brl(q.rbt12)],
            ],
            [45 * mm, 120 * mm],
        )
    )

    e.append(Paragraph("2. Resumo executivo", st["H2EFE"]))
    e.append(
        Paragraph(
            f"O diagnóstico indica nível de preparação <b>{s['nivel_preparacao']}</b> "
            f"({s['preparacao']}/100) e risco global <b>{s['classificacao']}</b> ({s['risco']}/100). "
            f"O modelo de recolhimento indicado é <b>{s['modelo']}</b>, considerando dependência B2B de "
            f"{s['dependencia_b2b']}%, potencial de crédito de {s['credito']}/100 e maturidade digital de "
            f"{s['maturidade_digital']}/100.",
            st["PEFE"],
        )
    )

    e.append(Paragraph("3. Indicadores (Radar Reforma)", st["H2EFE"]))
    e.append(
        _tabela(
            [
                ["Indicador", "Score (0-100)"],
                ["Preparação", s["preparacao"]],
                ["Risco global", s["risco"]],
                ["Potencial de crédito", s["credito"]],
                ["Potencial de economia", s["economia"]],
                ["Probabilidade de modelo híbrido", s["hibrido"]],
                ["Score geral da reforma", s["geral"]],
            ],
            [110 * mm, 55 * mm],
        )
    )

    e.append(Paragraph("4. Composição da carteira de clientes", st["H2EFE"]))
    e.append(
        _tabela(
            [["Perfil de cliente", "% das vendas"]]
            + [[lbl, f"{(q.vendas or {}).get(k, 0)}%"] for k, lbl in scoring.LABEL_VENDAS],
            [110 * mm, 55 * mm],
        )
    )

    e.append(Paragraph("5. Composição de compras", st["H2EFE"]))
    e.append(
        _tabela(
            [["Natureza da compra", "% das compras"]]
            + [[lbl, f"{(q.compras or {}).get(k, 0)}%"] for k, lbl in scoring.LABEL_COMPRAS],
            [110 * mm, 55 * mm],
        )
    )

    plano = list(empresa.plano_acao.all())
    if plano:
        e.append(Paragraph("6. Plano de ação recomendado", st["H2EFE"]))
        e.append(
            _tabela(
                [["Ação", "Prioridade", "Responsável", "Status"]]
                + [[p.acao, p.prioridade or "—", p.responsavel or "—", p.status] for p in plano],
                [80 * mm, 25 * mm, 35 * mm, 25 * mm],
            )
        )

    e.append(Paragraph("7. Prazos críticos", st["H2EFE"]))
    e.append(_tabela([["Data", "Evento"]] + [[d, t] for d, t in scoring.PRAZOS_CRITICOS], [55 * mm, 110 * mm]))

    if q.observacoes:
        e.append(Paragraph("8. Observações da empresa", st["H2EFE"]))
        e.append(Paragraph(q.observacoes, st["PEFE"]))

    e.append(Spacer(1, 14))
    e.append(
        Paragraph(
            "<font color='#4F81BD'>Este relatório tem caráter consultivo e foi elaborado pela EFE Contabilidade.</font>",
            st["PEFE"],
        )
    )

    doc.build(e)
    return buf.getvalue()
