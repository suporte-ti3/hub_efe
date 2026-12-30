from __future__ import annotations

"""
Exportação do fechamento no layout EXATO da V1.

Estratégia:
1. Copia o arquivo V1 e usa a cópia como template.
2. Mantém ordem/visibilidade das 12 abas, capa, imagens, cabeçalhos,
   rodapés, larguras, alturas, cores, bordas e configurações de impressão.
3. Substitui somente os dados das 7 tabelas que eram carregadas pelo Power Query.
4. Mantém "Recebto e Pgto" e "Pagtos Detalhados" como PivotTables reais.
5. Reescreve somente as duas queries que alimentam as PivotTables para que elas
   leiam as tabelas já preenchidas pelo Python, sem voltar à API Omie.
6. Atualiza os pivôs e reposiciona os totais de Faturamento/Boletos.

IMPORTANTE:
- Este módulo foi desenhado para Windows + Microsoft Excel + pywin32.
- O template esperado é a V1 mapeada em relatorio_fechamento_V1.xlsx.
- Não use pandas.to_excel/openpyxl neste fluxo; isso destruiria partes do template.
"""

import json
import math
import os
import shutil
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

import pandas as pd

from src.pipeline.fechamento import ResultadoFechamento


# ============================================================
# MAPA ESTRUTURAL DA V1
# ============================================================

ABAS_V1 = [
    "ContasCorrente",
    "Recebimentos",
    "Capa",
    "Recebto e Pgto",
    "Faturamento",
    "Boletos",
    "Pagtos Detalhados",
    "Categorias",
    "Pagamentos",
    "ClientesResumido",
    "mapaPlanoContas",
    "PlanoContas",
]

ABAS_VISIVEIS_V1 = {
    "Capa",
    "Recebto e Pgto",
    "Faturamento",
    "Boletos",
    "Pagtos Detalhados",
}

ABAS_OCULTAS_V1 = set(ABAS_V1) - ABAS_VISIVEIS_V1


COLUNAS_CONTAS_CORRENTE = [
    "nCodCC",
    "saldo_inicial",
    "tipo",
    "tipo_conta_corrente",
    "nao_fluxo",
    "nao_resumo",
    "inativo",
    "descricao",
    "Atualizado em ",
]

COLUNAS_CLIENTES = [
    "cnpj_cpf",
    "codigo_cliente",
    "codigo_cliente_integracao",
    "nome_fantasia",
    "razao_social",
    "Atualizado em",
]

COLUNAS_CATEGORIAS = [
    "codigo",
    "conta_despesa",
    "conta_receita",
    "conta_inativa",
    "descricao_padrao",
    "descricao",
    "totalizadora",
    "transferencia",
    "Atualizado em ",
]

COLUNAS_MOVIMENTOS_V1 = [
    "nCodTitulo",
    "nCodCliente",
    "cCodCategPrincipal",
    "cCodProjeto",
    "nCodCC",
    "cNatureza",
    "cNumTitulo",
    "nCodOS",
    "cNumOS",
    "cOrigem",
    "cStatus",
    "cTipo",
    "dDtConcilia",
    "dDtCredito",
    "dDtEmissao",
    "dDtPagamento",
    "dDtPrevisao",
    "dDtVenc",
    "nValorTitulo",
    "nDesconto",
    "nJuros",
    "nMulta",
    "nValLiquido",
    "nValPago",
    "nValAberto",
    "cLiquidado",
    "cCodCateg",
    "nDistrPercentual",
    "nDistrValor",
    "nValorFixo",
    "departamentos",
    "Valor",
    "cCodCategTotal",
    "cCodCategMargem",
    "UltimAtualizacao",
    "nDiasAtraso",
]

COLUNAS_FATURAMENTO = [
    "CNPJ/CPF",
    "Razáo Social/Nome",  # typo preservado da V1
    "Núm. NF",
    "Situação",
    "Data",
    "Valor NF (R$)",
]

COLUNAS_BOLETOS = [
    "CNPJ/CPF",
    "Razão Social",
    "Data de Pagamento",
    "Valor (R$)",
]

TABELAS_V1: dict[str, tuple[str, list[str]]] = {
    "ContasCorrente": ("ContasCorrente", COLUNAS_CONTAS_CORRENTE),
    "Recebimentos": ("Recebimentos", COLUNAS_MOVIMENTOS_V1),
    "Faturamento": ("Faturamento", COLUNAS_FATURAMENTO),
    "Boletos": ("Boletos", COLUNAS_BOLETOS),
    "Categorias": ("Categorias", COLUNAS_CATEGORIAS),
    "Pagamentos": ("Pagamentos", COLUNAS_MOVIMENTOS_V1),
    "ClientesResumido": ("ClientesResumido", COLUNAS_CLIENTES),
}

PIVOTS_V1 = {
    "Recebto e Pgto": {
        "nome": "Tabela dinâmica1",
        "linha": 5,
        "coluna": 2,  # B5
        "campos_linha": ["cNatureza", "ContasCorrente.descricao"],
        "campo_valor": "Valor",
        "titulo_valor": "Valor (R$)",
        "grand_total": "RESULTADO",
        "estilo": "PivotStyleLight8",
    },
    "Pagtos Detalhados": {
        "nome": "Tabela dinâmica1",
        "linha": 2,
        "coluna": 2,  # B2
        "campos_linha": ["descriçãoPC", "DescriçãoOmie", "Colaborador"],
        "campo_valor": "Valor",
        "titulo_valor": "Valor (R$)",
        "grand_total": "DESPESA TOTAL",
        "estilo": "PivotStyleLight1",
    },
}


# ============================================================
# QUERIES LOCAIS USADAS SOMENTE PELOS PIVÔS
# ============================================================

# A query da V1 originalmente dependia da query Pagamentos. Aqui ela lê
# diretamente a TABELA Pagamentos já preenchida pelo Python.
M_PAGTOS_DETALHADOS = r'''
let
    PagamentosFonte = Excel.CurrentWorkbook(){[Name="Pagamentos"]}[Content],
    ClientesFonte = Excel.CurrentWorkbook(){[Name="ClientesResumido"]}[Content],
    MapaFonte = Excel.CurrentWorkbook(){[Name="mapaPlanoContas"]}[Content],
    #"Pagamentos Tipados" = Table.TransformColumns(
        PagamentosFonte,
        {
            {"nCodCliente", each if _ = null then null else Text.From(_), type text},
            {"cCodCateg", each if _ = null then null else Text.From(_), type text}
        }
    ),
    #"Clientes Tipados" = Table.TransformColumns(
        ClientesFonte,
        {
            {"codigo_cliente", each if _ = null then null else Text.From(_), type text},
            {"nome_fantasia", each if _ = null then null else Text.Trim(Text.From(_)), type text},
            {"razao_social", each if _ = null then null else Text.Trim(Text.From(_)), type text}
        }
    ),
    #"Cabeçalhos Promovidos" = Table.PromoteHeaders(MapaFonte, [PromoteAllScalars=true]),
    #"Tipo Alterado" = Table.TransformColumnTypes(
        #"Cabeçalhos Promovidos",
        {
            {"codigoCategoriaOmie", type text},
            {"codigoPC", Int64.Type},
            {"DescriçãoOmie", type text},
            {"descriçãoPC", type text}
        }
    ),
    #"Consultas Mescladas" = Table.NestedJoin(
        #"Pagamentos Tipados",
        {"cCodCateg"},
        #"Tipo Alterado",
        {"codigoCategoriaOmie"},
        "Categorias",
        JoinKind.LeftOuter
    ),
    #"Categorias Expandido" = Table.ExpandTableColumn(
        #"Consultas Mescladas",
        "Categorias",
        {"DescriçãoOmie", "descriçãoPC"},
        {"DescriçãoOmie", "descriçãoPC"}
    ),
    #"Prefixos dos Grupos Removidos" = Table.TransformColumns(
        #"Categorias Expandido",
        {
            {
                "descriçãoPC",
                each
                    if _ <> null and Text.Length(_) >= 3 and Text.Middle(_, 1, 2) = ". "
                    then Text.Range(_, 3)
                    else _,
                type text
            }
        }
    ),
    #"Clientes Mesclados" = Table.NestedJoin(
        #"Prefixos dos Grupos Removidos",
        {"nCodCliente"},
        #"Clientes Tipados",
        {"codigo_cliente"},
        "Cliente",
        JoinKind.LeftOuter
    ),
    #"Clientes Expandidos" = Table.ExpandTableColumn(
        #"Clientes Mesclados",
        "Cliente",
        {"nome_fantasia", "razao_social"},
        {"nome_fantasia", "razao_social"}
    ),
    #"Colaborador Adicionado" = Table.AddColumn(
        #"Clientes Expandidos",
        "Colaborador",
        each
            if [cCodCateg] = "2.03.01" or [cCodCateg] = "2.10.98" then
                if [nome_fantasia] <> null and [nome_fantasia] <> "" then [nome_fantasia]
                else [razao_social]
            else null,
        type text
    )
in
    #"Colaborador Adicionado"
'''.strip()


# A query produz exatamente a fonte esperada pelo PivotCache da V1:
# 36 campos do movimento + ContasCorrente.descricao.
M_RECEBTO_E_PGTO = r'''
let
    RecebimentosFonte = Excel.CurrentWorkbook(){[Name="Recebimentos"]}[Content],
    PagamentosFonte = Excel.CurrentWorkbook(){[Name="Pagamentos"]}[Content],
    ContasFonte = Excel.CurrentWorkbook(){[Name="ContasCorrente"]}[Content],
    Movimentos = Table.Combine({RecebimentosFonte, PagamentosFonte}),
    #"Natureza Ajustada" = Table.TransformColumns(
        Movimentos,
        {
            {
                "cNatureza",
                each if _ = "R" then "1. Recebimento"
                     else if _ = "P" then "2. Pagamento"
                     else _,
                type text
            }
        }
    ),
    #"Consultas Mescladas" = Table.NestedJoin(
        #"Natureza Ajustada",
        {"nCodCC"},
        ContasFonte,
        {"nCodCC"},
        "ContasCorrente",
        JoinKind.LeftOuter
    ),
    #"Contas Correntes Expandido" = Table.ExpandTableColumn(
        #"Consultas Mescladas",
        "ContasCorrente",
        {"descricao"},
        {"ContasCorrente.descricao"}
    )
in
    #"Contas Correntes Expandido"
'''.strip()


# ============================================================
# PROJEÇÕES DOS DATAFRAMES PARA AS COLUNAS EXATAS DA V1
# ============================================================


def _agora_brasilia_naive() -> datetime:
    fuso = timezone(timedelta(hours=-3))
    return datetime.now(timezone.utc).astimezone(fuso).replace(tzinfo=None)


def _coluna_ou_na(df: pd.DataFrame, nome: str) -> pd.Series:
    if nome in df.columns:
        return df[nome]
    return pd.Series([pd.NA] * len(df), index=df.index)


def _projetar_clientes(df: pd.DataFrame, atualizado_em: datetime) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    out["cnpj_cpf"] = _coluna_ou_na(df, "CnpjCPF")
    out["codigo_cliente"] = _coluna_ou_na(df, "CodigoCliente")
    out["codigo_cliente_integracao"] = _coluna_ou_na(df, "CodigoClienteIntegracao")
    out["nome_fantasia"] = _coluna_ou_na(df, "NomeFantasia")
    out["razao_social"] = _coluna_ou_na(df, "RazaoSocial")
    out["Atualizado em"] = atualizado_em
    return out[COLUNAS_CLIENTES].reset_index(drop=True)


def _projetar_categorias(df: pd.DataFrame, atualizado_em: datetime) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    for coluna in COLUNAS_CATEGORIAS[:-1]:
        out[coluna] = _coluna_ou_na(df, coluna)
    out["Atualizado em "] = atualizado_em
    return out[COLUNAS_CATEGORIAS].reset_index(drop=True)


def _projetar_contas_correntes(df: pd.DataFrame, atualizado_em: datetime) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    for coluna in COLUNAS_CONTAS_CORRENTE[:-1]:
        out[coluna] = _coluna_ou_na(df, coluna)
    out["Atualizado em "] = atualizado_em
    return out[COLUNAS_CONTAS_CORRENTE].reset_index(drop=True)


def _projetar_movimentos(df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)

    for coluna in COLUNAS_MOVIMENTOS_V1:
        if coluna == "nDistrPercentual":
            if "nDistrPercentual" in df.columns:
                out[coluna] = df["nDistrPercentual"]
            else:
                out[coluna] = _coluna_ou_na(df, "PercentualRateio")

        elif coluna == "departamentos":
            if "departamentos" in df.columns:
                out[coluna] = df["departamentos"]
            else:
                out[coluna] = _coluna_ou_na(df, "DepartamentosRaw")

        else:
            out[coluna] = _coluna_ou_na(df, coluna)

    return out[COLUNAS_MOVIMENTOS_V1].reset_index(drop=True)


def _projetar_faturamento(df: pd.DataFrame) -> pd.DataFrame:
    faltantes = [c for c in COLUNAS_FATURAMENTO if c not in df.columns]
    if faltantes:
        raise ValueError(f"Faturamento sem colunas exigidas pela V1: {faltantes}")
    return df[COLUNAS_FATURAMENTO].copy().reset_index(drop=True)


def _projetar_boletos(df: pd.DataFrame) -> pd.DataFrame:
    faltantes = [c for c in COLUNAS_BOLETOS if c not in df.columns]
    if faltantes:
        raise ValueError(f"Boletos sem colunas exigidas pela V1: {faltantes}")
    return df[COLUNAS_BOLETOS].copy().reset_index(drop=True)


def preparar_bases_v1(resultado: ResultadoFechamento) -> dict[str, pd.DataFrame]:
    """Retorna somente as 7 bases que existem como tabelas na V1."""
    atualizado_em = _agora_brasilia_naive()

    return {
        "ContasCorrente": _projetar_contas_correntes(resultado.contas_correntes, atualizado_em),
        "Recebimentos": _projetar_movimentos(resultado.recebimentos),
        "Faturamento": _projetar_faturamento(resultado.faturamento),
        "Boletos": _projetar_boletos(resultado.boletos),
        "Categorias": _projetar_categorias(resultado.categorias, atualizado_em),
        "Pagamentos": _projetar_movimentos(resultado.pagamentos),
        "ClientesResumido": _projetar_clientes(resultado.clientes, atualizado_em),
    }


# ============================================================
# CONVERSÃO DE VALORES PYTHON/PANDAS -> EXCEL COM
# ============================================================


def _valor_excel(valor: Any) -> Any:
    if valor is None or valor is pd.NA:
        return None

    try:
        if pd.isna(valor):
            return None
    except (TypeError, ValueError):
        pass

    if isinstance(valor, pd.Timestamp):
        valor = valor.to_pydatetime()

    if isinstance(valor, datetime):
        if valor.tzinfo is not None:
            valor = valor.replace(tzinfo=None)
        return valor

    if isinstance(valor, date):
        return datetime(valor.year, valor.month, valor.day)

    if isinstance(valor, (dict, list, tuple, set)):
        return json.dumps(valor, ensure_ascii=False, default=str)

    # numpy scalars
    if hasattr(valor, "item"):
        try:
            return valor.item()
        except Exception:
            pass

    return valor


def _matriz_excel(df: pd.DataFrame) -> tuple[tuple[Any, ...], ...]:
    return tuple(
        tuple(_valor_excel(v) for v in linha)
        for linha in df.itertuples(index=False, name=None)
    )


# ============================================================
# VALIDAÇÃO DO TEMPLATE
# ============================================================


def _nomes_abas(wb) -> list[str]:
    return [wb.Worksheets(i).Name for i in range(1, wb.Worksheets.Count + 1)]


def _nomes_colunas_listobject(lo) -> list[str]:
    return [lo.ListColumns(i).Name for i in range(1, lo.ListColumns.Count + 1)]


def _validar_template(wb) -> None:
    nomes = _nomes_abas(wb)
    if nomes != ABAS_V1:
        raise ValueError(
            "O arquivo informado não corresponde à V1 mapeada. "
            f"Abas esperadas: {ABAS_V1}. Abas encontradas: {nomes}."
        )

    for aba, (nome_tabela, colunas) in TABELAS_V1.items():
        ws = wb.Worksheets(aba)
        try:
            lo = ws.ListObjects(nome_tabela)
        except Exception as exc:
            raise ValueError(f"Tabela {nome_tabela!r} não encontrada em {aba!r}.") from exc

        atuais = _nomes_colunas_listobject(lo)
        if atuais != colunas:
            raise ValueError(
                f"Estrutura da tabela {nome_tabela!r} divergiu da V1. "
                f"Esperado: {colunas}. Encontrado: {atuais}."
            )

    for aba, cfg in PIVOTS_V1.items():
        ws = wb.Worksheets(aba)
        try:
            ws.PivotTables(cfg["nome"])
        except Exception as exc:
            raise ValueError(
                f"PivotTable {cfg['nome']!r} não encontrada na aba {aba!r}."
            ) from exc


# ============================================================
# TABELAS EXCEL
# ============================================================


def _desabilitar_refresh_querytable(lo) -> None:
    try:
        qt = lo.QueryTable
        qt.RefreshOnFileOpen = False
        try:
            qt.EnableRefresh = False
        except Exception:
            pass
        try:
            qt.BackgroundQuery = False
        except Exception:
            pass
    except Exception:
        pass


def _capturar_formatos_colunas(lo) -> dict[str, Any]:
    formatos: dict[str, Any] = {}
    for i in range(1, lo.ListColumns.Count + 1):
        col = lo.ListColumns(i)
        try:
            # Funciona mesmo quando há várias linhas; retorna um único valor se uniforme.
            formatos[col.Name] = col.Range.NumberFormat
        except Exception:
            formatos[col.Name] = None
    return formatos


def _aplicar_formatos_colunas(lo, formatos: dict[str, Any]) -> None:
    if lo.DataBodyRange is None:
        return
    for i in range(1, lo.ListColumns.Count + 1):
        col = lo.ListColumns(i)
        fmt = formatos.get(col.Name)
        if fmt is None:
            continue
        try:
            col.DataBodyRange.NumberFormat = fmt
        except Exception:
            pass


def _recriar_listobject_estatico(ws, lo, df: pd.DataFrame, excel) -> Any:
    """Fallback: transforma a saída antiga do Power Query em ListObject estático."""
    xlSrcRange = 1
    xlYes = 1

    nome = lo.Name
    estilo = lo.TableStyle
    inicio_linha = lo.Range.Row
    inicio_coluna = lo.Range.Column
    old_range = lo.Range

    try:
        lo.Unlist()
    except Exception:
        # Se não for possível unlist, remove o objeto e limpa os dados.
        try:
            lo.Delete()
        except Exception:
            pass

    try:
        old_range.ClearContents()
    except Exception:
        pass

    n_linhas = len(df)
    n_colunas = len(df.columns)
    fim_linha = inicio_linha + max(n_linhas, 1)
    fim_coluna = inicio_coluna + n_colunas - 1

    alvo = ws.Range(
        ws.Cells(inicio_linha, inicio_coluna),
        ws.Cells(fim_linha, fim_coluna),
    )

    # Cabeçalho + uma linha em branco quando não houver dados.
    ws.Range(
        ws.Cells(inicio_linha, inicio_coluna),
        ws.Cells(inicio_linha, fim_coluna),
    ).Value = (tuple(df.columns),)

    if n_linhas:
        ws.Range(
            ws.Cells(inicio_linha + 1, inicio_coluna),
            ws.Cells(inicio_linha + n_linhas, fim_coluna),
        ).Value = _matriz_excel(df)

    novo = ws.ListObjects.Add(xlSrcRange, alvo, None, xlYes)
    novo.Name = nome
    try:
        novo.TableStyle = estilo
    except Exception:
        pass

    if not n_linhas and novo.DataBodyRange is not None:
        novo.DataBodyRange.ClearContents()

    return novo


def _escrever_tabela(ws, nome_tabela: str, df: pd.DataFrame, excel) -> None:
    lo = ws.ListObjects(nome_tabela)

    esperadas = _nomes_colunas_listobject(lo)
    atuais = list(df.columns)
    if atuais != esperadas:
        raise ValueError(
            f"DataFrame para {nome_tabela!r} não está no schema exato da V1. "
            f"Esperado: {esperadas}. Recebido: {atuais}."
        )

    formatos = _capturar_formatos_colunas(lo)
    _desabilitar_refresh_querytable(lo)

    inicio_linha = lo.Range.Row
    inicio_coluna = lo.Range.Column
    old_range = lo.Range

    # Limpa todos os valores anteriores para impedir sobras quando a nova base for menor.
    try:
        if lo.DataBodyRange is not None:
            lo.DataBodyRange.ClearContents()
    except Exception:
        pass

    n_linhas = len(df)
    n_colunas = len(df.columns)
    fim_linha = inicio_linha + max(n_linhas, 1)
    fim_coluna = inicio_coluna + n_colunas - 1

    novo_range = ws.Range(
        ws.Cells(inicio_linha, inicio_coluna),
        ws.Cells(fim_linha, fim_coluna),
    )

    # As tabelas da V1 eram saídas de Power Query. Para impedir que um futuro
    # Refresh All volte a consultar a Omie e substitua os dados do Python,
    # convertemos cada saída em um ListObject ESTÁTICO, mantendo nome, posição,
    # estilo e formatos de coluna. Visualmente continua sendo a mesma tabela.
    lo = _recriar_listobject_estatico(ws, lo, df, excel)

    _aplicar_formatos_colunas(lo, formatos)

    # Se a nova tabela for menor, garante que sobras da faixa antiga fiquem vazias.
    try:
        if old_range.Row + old_range.Rows.Count - 1 > fim_linha:
            ws.Range(
                ws.Cells(fim_linha + 1, inicio_coluna),
                ws.Cells(old_range.Row + old_range.Rows.Count - 1, fim_coluna),
            ).ClearContents()
    except Exception:
        pass


# ============================================================
# TOTAIS / CAPA / IMPRESSÃO
# ============================================================


def _preparar_total_antes_da_tabela(ws, old_total_row: int, new_total_row: int, col_ini: str, col_fim: str) -> None:
    # Crescimento: copia o total para baixo ANTES que a tabela cresça sobre a linha antiga.
    if new_total_row > old_total_row:
        ws.Range(f"{col_ini}{old_total_row}:{col_fim}{old_total_row}").Copy(
            Destination=ws.Range(f"{col_ini}{new_total_row}:{col_fim}{new_total_row}")
        )


def _finalizar_total_depois_da_tabela(
    ws,
    old_total_row: int,
    new_total_row: int,
    col_ini: str,
    col_fim: str,
    configurador,
) -> None:
    # Encolhimento: a linha destino estava dentro da antiga tabela; copie depois do resize.
    if new_total_row < old_total_row:
        ws.Range(f"{col_ini}{old_total_row}:{col_fim}{old_total_row}").Copy(
            Destination=ws.Range(f"{col_ini}{new_total_row}:{col_fim}{new_total_row}")
        )

    configurador(new_total_row)

    if new_total_row != old_total_row:
        try:
            ws.Range(f"{col_ini}{old_total_row}:{col_fim}{old_total_row}").ClearContents()
        except Exception:
            pass


def _atualizar_faturamento(ws, df: pd.DataFrame, excel) -> None:
    lo = ws.ListObjects("Faturamento")
    old_end = lo.Range.Row + lo.Range.Rows.Count - 1
    old_total = old_end + 2

    # Cabeçalho em linha 2; fim = 2 + quantidade de dados.
    new_end = lo.Range.Row + len(df)
    new_total = new_end + 2

    _preparar_total_antes_da_tabela(ws, old_total, new_total, "E", "F")
    _escrever_tabela(ws, "Faturamento", df, excel)

    def configurar(row: int) -> None:
        ws.Range(f"E{row}").Value = "TOTAL:"
        ws.Range(f"F{row}").Formula = "=SUM(Faturamento[Valor NF (R$)])"

    _finalizar_total_depois_da_tabela(
        ws, old_total, new_total, "E", "F", configurar
    )

    ws.PageSetup.PrintArea = f"$A$1:$F${new_total}"


def _atualizar_boletos(ws, df: pd.DataFrame, excel) -> None:
    lo = ws.ListObjects("Boletos")
    old_end = lo.Range.Row + lo.Range.Rows.Count - 1
    old_total = old_end + 2

    new_end = lo.Range.Row + len(df)
    new_total = new_end + 2

    _preparar_total_antes_da_tabela(ws, old_total, new_total, "C", "D")
    _escrever_tabela(ws, "Boletos", df, excel)

    def configurar(row: int) -> None:
        ws.Range(f"C{row}").Value = "TOTAL:"
        ws.Range(f"D{row}").Formula = "=SUM(Boletos[Valor (R$)])"

    _finalizar_total_depois_da_tabela(
        ws, old_total, new_total, "C", "D", configurar
    )

    ws.PageSetup.PrintArea = f"$A$1:$D${new_total}"


def _atualizar_capa(wb, data_inicial: date) -> None:
    ws = wb.Worksheets("Capa")
    # B26:D27 já é uma célula mesclada na V1; não alterar merge nem estilo.
    ws.Range("B26").Value = datetime(data_inicial.year, data_inicial.month, 1)


# ============================================================
# POWER QUERY / PIVOTS
# ============================================================


def _desabilitar_refresh_automatico(wb) -> None:
    for i in range(1, wb.Connections.Count + 1):
        conn = wb.Connections(i)
        try:
            oledb = conn.OLEDBConnection
            oledb.RefreshOnFileOpen = False
            try:
                oledb.EnableRefresh = False
            except Exception:
                pass
            try:
                oledb.BackgroundQuery = False
            except Exception:
                pass
        except Exception:
            pass

    for ws_i in range(1, wb.Worksheets.Count + 1):
        ws = wb.Worksheets(ws_i)
        for qt_i in range(1, ws.QueryTables.Count + 1):
            qt = ws.QueryTables(qt_i)
            try:
                qt.RefreshOnFileOpen = False
            except Exception:
                pass
            try:
                qt.BackgroundQuery = False
            except Exception:
                pass


def _reescrever_queries_pivots(wb) -> None:
    wb.Queries("Pagtos Detalhados").Formula = M_PAGTOS_DETALHADOS
    wb.Queries("Recebto e Pgto").Formula = M_RECEBTO_E_PGTO


def _restaurar_formulas_mapa_plano_contas(wb) -> None:
    """Restaura referências estruturadas perdidas ao recriar Categorias."""
    faixa = wb.Names("mapaPlanoContas").RefersToRange
    ws = faixa.Worksheet
    primeira_linha = faixa.Row + 1  # a primeira linha contém os cabeçalhos
    ultima_linha = faixa.Row + faixa.Rows.Count - 1

    primeira_descricao = ws.Range(f"C{primeira_linha}")
    primeira_grupo = ws.Range(f"D{primeira_linha}")

    primeira_descricao.Formula = (
        f"=VLOOKUP(A{primeira_linha},Categorias[#All],6,FALSE)"
    )
    primeira_grupo.Formula = (
        f'=IFERROR(VLOOKUP(B{primeira_linha},PlanoContas!$A:$B,2,FALSE),"")'
    )

    ws.Range(f"C{primeira_linha}:C{ultima_linha}").FillDown()
    ws.Range(f"D{primeira_linha}:D{ultima_linha}").FillDown()


def _refresh_connection(wb, excel, nome: str) -> None:
    conn = wb.Connections(nome)
    try:
        oledb = conn.OLEDBConnection
        try:
            oledb.BackgroundQuery = False
        except Exception:
            pass
        oledb.RefreshOnFileOpen = False
        try:
            oledb.EnableRefresh = True
        except Exception:
            pass
    except Exception:
        pass

    conn.Refresh()

    try:
        excel.CalculateUntilAsyncQueriesDone()
    except Exception:
        pass


def _configurar_pivot_pagamentos_detalhados(pt) -> None:
    """Adiciona o colaborador como terceiro nível da PivotTable."""
    xlRowField = 1

    for posicao, nome in enumerate(
        PIVOTS_V1["Pagtos Detalhados"]["campos_linha"],
        start=1,
    ):
        campo = pt.PivotFields(nome)
        campo.Orientation = xlRowField
        campo.Position = posicao

    # O Excel controla os botões +/- para a PivotTable inteira, não por item.
    # Como apenas duas categorias possuem detalhamento nominal, ocultamos os
    # indicadores globais e deixamos essas categorias abertas por padrão.
    try:
        pt.ShowDrillIndicators = False
    except Exception:
        pass

    try:
        pt.ShowTableStyleRowStripes = False
    except Exception:
        pass

    for nome in PIVOTS_V1["Pagtos Detalhados"]["campos_linha"]:
        try:
            pt.PivotFields(nome).LayoutBlankLine = False
        except Exception:
            pass


def _configurar_exibicao_de_colaboradores(pt) -> None:
    """Exibe nomes somente nos dois grupos que possuem detalhamento nominal."""
    campo_categoria = pt.PivotFields("DescriçãoOmie")
    itens = campo_categoria.PivotItems()
    for indice in range(1, itens.Count + 1):
        try:
            itens.Item(indice).ShowDetail = False
        except Exception:
            # Alguns itens antigos/inativos do cache podem não aceitar a operação.
            pass

    for descricao in (
        "Salários",
        "Antecipação de Distribuição de Lucros",
    ):
        try:
            campo_categoria.PivotItems(descricao).ShowDetail = True
        except Exception:
            # O item pode não existir em um mês sem movimentação na categoria.
            pass


def _cor_excel(vermelho: int, verde: int, azul: int) -> int:
    return vermelho + (verde << 8) + (azul << 16)


def _formatar_item_pivot(item, cor_fundo: int, cor_texto: int, negrito: bool) -> None:
    rotulo = item.LabelRange
    valor = item.DataRange
    linha = rotulo.Worksheet.Range(rotulo, valor)

    linha.Interior.Color = cor_fundo
    rotulo.Font.Color = cor_texto
    rotulo.Font.Bold = negrito
    valor.Font.Color = _cor_excel(255, 0, 0)
    valor.Font.Bold = negrito


def _formatar_hierarquia_pagamentos_detalhados(pt) -> None:
    """Aplica uma identidade visual fixa a cada nível da hierarquia."""
    estilos = {
        "descriçãoPC": (
            _cor_excel(217, 217, 217),
            _cor_excel(0, 0, 0),
            True,
        ),
        "DescriçãoOmie": (
            _cor_excel(255, 255, 255),
            _cor_excel(0, 0, 0),
            False,
        ),
        "Colaborador": (
            _cor_excel(231, 230, 230),
            _cor_excel(117, 117, 117),
            False,
        ),
    }

    for nome_campo, estilo in estilos.items():
        itens = pt.PivotFields(nome_campo).PivotItems()
        for indice in range(1, itens.Count + 1):
            try:
                _formatar_item_pivot(itens.Item(indice), *estilo)
            except Exception:
                # Itens antigos, filtrados ou recolhidos podem não ter faixa visível.
                pass

def _refresh_pivots(wb, excel) -> None:
    # Recalcula mapaPlanoContas (C/D possuem fórmulas dependentes de Categorias).
    try:
        excel.CalculateFullRebuild()
    except Exception:
        excel.CalculateFull()

    # Só estas duas conexões podem atualizar; as bases foram preenchidas pelo Python.
    _refresh_connection(wb, excel, "Consulta - Pagtos Detalhados")
    _refresh_connection(wb, excel, "Consulta - Recebto e Pgto")

    for aba, cfg in PIVOTS_V1.items():
        ws = wb.Worksheets(aba)
        pt = ws.PivotTables(cfg["nome"])
        try:
            pt.PivotCache().Refresh()
        except Exception:
            pass

        if aba == "Pagtos Detalhados":
            _configurar_pivot_pagamentos_detalhados(pt)

        pt.RefreshTable()

        if aba == "Pagtos Detalhados":
            _configurar_exibicao_de_colaboradores(pt)
            _formatar_hierarquia_pagamentos_detalhados(pt)

    # A V1 possui Print_Area explícita para Recebto e Pgto.
    ws = wb.Worksheets("Recebto e Pgto")
    pt = ws.PivotTables(PIVOTS_V1["Recebto e Pgto"]["nome"])
    try:
        ultima = pt.TableRange2.Row + pt.TableRange2.Rows.Count - 1
        ws.PageSetup.PrintArea = f"$A$1:$D${max(15, ultima + 2)}"
    except Exception:
        ws.PageSetup.PrintArea = "$A$1:$D$15"


# ============================================================
# ESTADO FINAL DAS ABAS
# ============================================================


def _restaurar_visibilidade_v1(wb) -> None:
    xlSheetVisible = -1
    xlSheetHidden = 0

    for nome in ABAS_V1:
        ws = wb.Worksheets(nome)
        ws.Visible = xlSheetVisible if nome in ABAS_VISIVEIS_V1 else xlSheetHidden


# ============================================================
# EXPORTAÇÃO PRINCIPAL
# ============================================================


def exportar_excel_v1(
    resultado: ResultadoFechamento,
    caminho_template_v1: str | Path,
    caminho_saida: str | Path,
    data_inicial: date,
    callback_progresso: Callable[[str], None] | None = None,
) -> Path:
    """
    Gera o Excel final mantendo o visual/estrutura da V1.

    O arquivo de saída é uma cópia do template V1. Portanto capa, estilos,
    PivotTables, imagens de cabeçalho, layout de impressão e abas manuais são
    preservados pelo próprio Excel, em vez de serem reconstruídos.
    """

    if os.name != "nt":
        raise RuntimeError(
            "A exportação fiel à V1 exige Windows + Microsoft Excel + pywin32."
        )

    try:
        import pythoncom
        import win32com.client
    except ImportError as exc:
        raise RuntimeError(
            "pywin32 não está instalado no ambiente. Execute: pip install pywin32"
        ) from exc

    template = Path(caminho_template_v1).resolve()
    saida = Path(caminho_saida).resolve()

    if not template.exists():
        raise FileNotFoundError(f"Template V1 não encontrado: {template}")

    if template == saida:
        raise ValueError("O arquivo de saída não pode sobrescrever o template V1.")

    saida.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(template, saida)

    bases = preparar_bases_v1(resultado)

    pythoncom.CoInitialize()
    excel = None
    wb = None
    calculo_original = None

    # Constantes do Excel para não depender de geração de makepy.
    xlCalculationManual = -4135
    xlCalculationAutomatic = -4105

    try:
        excel = win32com.client.DispatchEx("Excel.Application")
        excel.Visible = False
        excel.DisplayAlerts = False
        excel.ScreenUpdating = False
        excel.EnableEvents = False
        try:
            excel.AskToUpdateLinks = False
        except Exception:
            pass

        wb = excel.Workbooks.Open(
            str(saida),
            UpdateLinks=0,
            ReadOnly=False,
        )

        # Algumas versões do Excel não permitem alterar Calculation enquanto
        # a instância ainda não possui nenhuma pasta de trabalho aberta.
        calculo_original = excel.Calculation
        excel.Calculation = xlCalculationManual

        _validar_template(wb)
        _desabilitar_refresh_automatico(wb)
        if callback_progresso is not None:
            callback_progresso("excel_tabelas")

        # ----------------------------------------------------
        # Tabelas ocultas / bases técnicas
        # ----------------------------------------------------
        _escrever_tabela(
            wb.Worksheets("ContasCorrente"),
            "ContasCorrente",
            bases["ContasCorrente"],
            excel,
        )

        _escrever_tabela(
            wb.Worksheets("Recebimentos"),
            "Recebimentos",
            bases["Recebimentos"],
            excel,
        )

        _escrever_tabela(
            wb.Worksheets("Categorias"),
            "Categorias",
            bases["Categorias"],
            excel,
        )

        _escrever_tabela(
            wb.Worksheets("Pagamentos"),
            "Pagamentos",
            bases["Pagamentos"],
            excel,
        )

        _escrever_tabela(
            wb.Worksheets("ClientesResumido"),
            "ClientesResumido",
            bases["ClientesResumido"],
            excel,
        )

        # ----------------------------------------------------
        # Tabelas visíveis com total/layout específico
        # ----------------------------------------------------
        _atualizar_faturamento(
            wb.Worksheets("Faturamento"),
            bases["Faturamento"],
            excel,
        )

        _atualizar_boletos(
            wb.Worksheets("Boletos"),
            bases["Boletos"],
            excel,
        )

        # ----------------------------------------------------
        # Capa
        # ----------------------------------------------------
        _atualizar_capa(wb, data_inicial)

        # ----------------------------------------------------
        # PivotTables reais
        # ----------------------------------------------------
        if callback_progresso is not None:
            callback_progresso("excel_pivots")
        _restaurar_formulas_mapa_plano_contas(wb)
        _reescrever_queries_pivots(wb)

        # Fórmulas de mapaPlanoContas dependem de Categorias.
        excel.Calculation = xlCalculationAutomatic
        try:
            excel.CalculateFullRebuild()
        except Exception:
            excel.CalculateFull()

        _refresh_pivots(wb, excel)

        # ----------------------------------------------------
        # Estado visual final
        # ----------------------------------------------------
        _restaurar_visibilidade_v1(wb)

        # Mantém a aba ativa da V1: Recebto e Pgto.
        try:
            wb.Worksheets("Recebto e Pgto").Activate()
        except Exception:
            pass

        # Salva no mesmo formato .xlsx.
        if callback_progresso is not None:
            callback_progresso("excel_salvando")
        wb.Save()

        # Validação final antes de fechar.
        _validar_template(wb)

        return saida

    except Exception:
        # Não deixa um arquivo parcialmente atualizado parecendo válido.
        try:
            if wb is not None:
                wb.Close(SaveChanges=False)
                wb = None
        except Exception:
            pass

        try:
            if saida.exists():
                saida.unlink()
        except Exception:
            pass

        raise

    finally:
        try:
            if wb is not None:
                wb.Close(SaveChanges=True)
        except Exception:
            pass

        if excel is not None:
            if calculo_original is not None:
                try:
                    excel.Calculation = calculo_original
                except Exception:
                    pass
            try:
                excel.EnableEvents = True
                excel.ScreenUpdating = True
            except Exception:
                pass
            try:
                excel.Quit()
            except Exception:
                pass

        pythoncom.CoUninitialize()


# Compatibilidade com o nome usado na versão anterior do projeto.
def exportar_excel_auditoria(
    resultado: ResultadoFechamento,
    caminho_saida: str | Path,
    caminho_template_v1: str | Path,
    data_inicial: date,
) -> Path:
    return exportar_excel_v1(
        resultado=resultado,
        caminho_template_v1=caminho_template_v1,
        caminho_saida=caminho_saida,
        data_inicial=data_inicial,
    )
