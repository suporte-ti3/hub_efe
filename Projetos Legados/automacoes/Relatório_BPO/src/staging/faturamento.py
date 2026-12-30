from __future__ import annotations

import pandas as pd

from src.staging.documentos import normalizar_documento


COLUNAS_DETALHES = [
    "cCPFCNPJCliente",
    "cCodCateg",
    "cCodIntTitulo",
    "cGrupo",
    "cNatureza",
    "cNumDocFiscal",
    "cNumParcela",
    "cNumTitulo",
    "cOrigem",
    "cStatus",
    "cTipo",
    "dDtEmissao",
    "dDtPagamento",
    "dDtPrevisao",
    "dDtRegistro",
    "dDtVenc",
    "nCodCC",
    "nCodCliente",
    "nCodNF",
    "nCodTitRepet",
    "nCodTitulo",
    "nValorTitulo",
    "cNumCtr",
    "cNumOS",
    "cOperacao",
    "nCodCtr",
    "nCodOS",
    "cHrConcilia",
    "dDtConcilia",
    "dDtCredito",
    "nCodBaixa",
    "nCodMovCC",
    "nCodMovCCRepet",
    "nValorMovCC",
]


COLUNAS_RESUMO = [
    "cLiquidado",
    "nDesconto",
    "nJuros",
    "nMulta",
    "nValAberto",
    "nValLiquido",
    "nValPago",
]


def transformar_faturamento(
    raw_faturamento: list[dict],
    clientes: pd.DataFrame,
) -> pd.DataFrame:
    """
    Reproduz a consulta Faturamento da V1.

    Importante:
    NÃO expande rateios de categorias.
    Deve existir uma linha por movimento/NF.
    """

    registros = []

    # ========================================================
    # EXPANDIR SOMENTE DETALHES + RESUMO
    # ========================================================

    for movimento in raw_faturamento:

        detalhes = movimento.get(
            "detalhes"
        ) or {}

        resumo = movimento.get(
            "resumo"
        ) or {}

        registro = {}

        for coluna in COLUNAS_DETALHES:
            registro[coluna] = detalhes.get(
                coluna
            )

        for coluna in COLUNAS_RESUMO:
            registro[coluna] = resumo.get(
                coluna
            )

        registros.append(
            registro
        )

    df = pd.DataFrame(
        registros
    )


    # ========================================================
    # TIPOS
    # ========================================================

    for coluna in [
        "nCodCliente",
        "nCodNF",
        "nCodTitulo",
        "nCodCC",
    ]:

        if coluna in df.columns:

            df[coluna] = (
                df[coluna]
                .astype("string")
                .str.strip()
            )


    for coluna in [
        "nValorTitulo",
        "nValAberto",
        "nValPago",
    ]:

        df[coluna] = pd.to_numeric(
            df[coluna],
            errors="coerce",
        )


    df["dDtEmissao"] = pd.to_datetime(
        df["dDtEmissao"],
        errors="coerce",
        dayfirst=True,
    )


    # ========================================================
    # cGrupo = CONTA_A_RECEBER
    # ========================================================

    df = df.loc[
        df["cGrupo"]
        == "CONTA_A_RECEBER"
    ].copy()


    # ========================================================
    # JOIN COM CLIENTES
    # ========================================================
    #
    # Primeiro tenta o identificador interno da Omie. Alguns movimentos,
    # porém, não trazem esse identificador de forma compatível com o
    # cadastro de clientes. Nesses casos, reproduzimos o cruzamento da V1
    # pelo CNPJ/CPF normalizado.
    # ========================================================

    clientes_join = clientes[
        [
            "CodigoCliente",
            "CnpjCPF",
            "RazaoSocial",
        ]
    ].copy()

    clientes_join["CodigoCliente"] = (
        clientes_join[
            "CodigoCliente"
        ]
        .astype("string")
        .str.strip()
    )

    clientes_join["DocumentoNormalizado"] = normalizar_documento(
        clientes_join["CnpjCPF"]
    )
    df["DocumentoNormalizado"] = normalizar_documento(
        df["cCPFCNPJCliente"]
    )

    quantidade_antes = len(df)

    df = df.merge(
        clientes_join[["CodigoCliente", "RazaoSocial"]].rename(
            columns={"RazaoSocial": "RazaoSocialPorCodigo"}
        ),
        how="left",
        left_on="nCodCliente",
        right_on="CodigoCliente",
        validate="many_to_one",
    )

    if len(df) != quantidade_antes:

        raise ValueError(
            "O join de Faturamento com Clientes "
            "alterou a quantidade de registros."
        )

    clientes_por_documento = (
        clientes_join.loc[
            clientes_join["DocumentoNormalizado"].notna(),
            ["DocumentoNormalizado", "RazaoSocial"],
        ]
        .drop_duplicates(subset=["DocumentoNormalizado"], keep="first")
        .rename(columns={"RazaoSocial": "RazaoSocialPorDocumento"})
    )

    df = df.merge(
        clientes_por_documento,
        how="left",
        on="DocumentoNormalizado",
        validate="many_to_one",
    )

    if len(df) != quantidade_antes:
        raise ValueError(
            "O fallback de Faturamento por CNPJ/CPF "
            "alterou a quantidade de registros."
        )

    df["RazaoSocial"] = df["RazaoSocialPorCodigo"].fillna(
        df["RazaoSocialPorDocumento"]
    )


    # ========================================================
    # COLUNAS DA V1
    # ========================================================

    df = df[
        [
            "cCPFCNPJCliente",
            "RazaoSocial",
            "cNumDocFiscal",
            "cStatus",
            "dDtEmissao",
            "nValorTitulo",
            "nValAberto",
            "nValPago",
        ]
    ].copy()


    # ========================================================
    # CLASSIFICAR POR NF
    # ========================================================

    df = df.sort_values(
        "cNumDocFiscal",
        na_position="last",
    )


    # ========================================================
    # REMOVE NF NULA
    #
    # V1:
    # [cNumDocFiscal] <> null
    # ========================================================

    df = df.loc[
        df["cNumDocFiscal"].notna()
    ].copy()

    # A aba representa exclusivamente notas fiscais. Lançamentos manuais
    # podem usar cNumDocFiscal como campo de descrição (por exemplo,
    # "CONFIRMAR CATEGORIA") e não devem ser exibidos como NF.
    numero_nf = df["cNumDocFiscal"].astype("string").str.strip()
    df = df.loc[
        numero_nf.str.fullmatch(r"\d+", na=False)
    ].copy()
    df["cNumDocFiscal"] = numero_nf.loc[df.index]


    # ========================================================
    # STATUS EM PROPER CASE
    # ========================================================

    df["cStatus"] = (
        df["cStatus"]
        .astype("string")
        .str.title()
    )


    # ========================================================
    # ORDEM FINAL DA V1
    # ========================================================

    df = df[
        [
            "cCPFCNPJCliente",
            "RazaoSocial",
            "cNumDocFiscal",
            "cStatus",
            "dDtEmissao",
            "nValorTitulo",
            "nValPago",
            "nValAberto",
        ]
    ].copy()


    # ========================================================
    # NOMES EXATOS DA V1
    # ========================================================

    df = df.rename(
        columns={
            "cCPFCNPJCliente": "CNPJ/CPF",
            "RazaoSocial": "Razáo Social/Nome",
            "cNumDocFiscal": "Núm. NF",
            "cStatus": "Situação",
            "dDtEmissao": "Data",
            "nValorTitulo": "Valor NF (R$)",
            "nValPago": "Valor Recebido (R$)",
            "nValAberto": "Valor em Aberto (R$)",
        }
    )

    return df.reset_index(
        drop=True
    )
