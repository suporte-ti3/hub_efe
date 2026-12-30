from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pandas as pd

from src.staging.movimentos import (
    calcular_valor,
    calcular_valor_base,
)


CATEGORIAS_EXCLUIDAS_PAGAMENTOS = {
    "2.01.98",
    "2.01.99",
    "2.08.99",
}

CONTA_EXCLUIDA_PAGAMENTOS = "2685663536"


COLUNAS_DATA = [
    "dDtConcilia",
    "dDtCredito",
    "dDtEmissao",
    "dDtPagamento",
    "dDtPrevisao",
    "dDtVenc",
]


def _calcular_data_credito(
    linha: pd.Series,
):
    """
    Reproduz a regra da V1 para preenchimento de dDtCredito.

    Essa regra só é utilizada quando dDtCredito está vazio.
    """

    data_credito = linha.get("dDtCredito")

    # Se já existe crédito, preserva.
    if pd.notna(data_credito):
        return data_credito

    status = linha.get("cStatus")
    liquidado = linha.get("cLiquidado")

    data_vencimento = linha.get("dDtVenc")
    data_previsao = linha.get("dDtPrevisao")
    data_pagamento = linha.get("dDtPagamento")

    if status == "ATRASADO":
        return data_vencimento

    if status in {
        "A VENCER",
        "PREVISAO",
    }:
        return data_previsao

    if status == "VENCE HOJE":

        if pd.notna(data_vencimento):

            return (
                data_vencimento
                + pd.Timedelta(days=1)
            )

        return pd.NaT

    if liquidado == "N":
        return data_previsao

    if status == "PAGO":
        return data_pagamento

    if pd.notna(data_pagamento):
        return data_pagamento

    return data_vencimento


def _calcular_dias_atraso(
    linha: pd.Series,
    hoje: pd.Timestamp,
) -> int:
    """
    Reproduz exatamente o comportamento efetivo da V1.

    Na V1 existe um segundo teste para ATRASADO,
    mas ele é inalcançável porque repete a mesma condição.

    Portanto:
        ATRASADO -> hoje - vencimento
        demais    -> 0
    """

    if linha.get("cStatus") != "ATRASADO":
        return 0

    data_vencimento = linha.get("dDtVenc")

    if pd.isna(data_vencimento):
        return 0

    return int(
        (
            hoje
            - data_vencimento.normalize()
        ).days
    )


def preparar_pagamentos(
    stg_pagamentos_base: pd.DataFrame,
) -> pd.DataFrame:

    df = stg_pagamentos_base.copy()

    # ========================================================
    # CÓDIGOS
    # ========================================================

    for coluna in [
        "nCodCC",
        "nCodCliente",
        "nCodTitulo",
        "nCodNF",
        "nCodOS",
    ]:

        if coluna in df.columns:

            df[coluna] = (
                df[coluna]
                .astype("string")
                .str.strip()
            )


    # ========================================================
    # CAMPOS NUMÉRICOS
    # ========================================================

    colunas_numericas = [
        "nValorTitulo",
        "nValAberto",
        "nValPago",
        "nValLiquido",
        "nDesconto",
        "nJuros",
        "nMulta",
        "PercentualRateio",
        "nDistrValor",
    ]

    for coluna in colunas_numericas:

        if coluna in df.columns:

            df[coluna] = pd.to_numeric(
                df[coluna],
                errors="coerce",
            )


    # ========================================================
    # DATAS
    # ========================================================

    for coluna in COLUNAS_DATA:

        if coluna in df.columns:

            df[coluna] = pd.to_datetime(
                df[coluna],
                errors="coerce",
                dayfirst=True,
            )


    # ========================================================
    # VALOR
    # ========================================================

    df["ValorBase"] = df.apply(
        calcular_valor_base,
        axis=1,
    )

    df["Valor"] = df.apply(
        calcular_valor,
        axis=1,
    )


    # ========================================================
    # DATA DE CRÉDITO CONSIDERADA
    # ========================================================

    df["dDtCredito"] = df.apply(
        _calcular_data_credito,
        axis=1,
    )


    # ========================================================
    # CATEGORIA EFETIVA
    # ========================================================

    # Na nossa arquitetura mantemos explicitamente:
    #
    # cCodCategPrincipal
    # cCodCategRateio
    # cCodCategEfetiva
    #
    # Para compatibilidade com a V1, cCodCateg passa
    # a representar a categoria efetiva.

    df["cCodCateg"] = (
        df["cCodCategEfetiva"]
        .astype("string")
        .str.strip()
    )

    df["cCodCategTotal"] = (
        df["cCodCateg"]
        .str[:4]
    )

    df["cCodCategMargem"] = (
        df["cCodCateg"]
    )

    # Mantemos também o nome que já estávamos usando
    # internamente.
    df["CategoriaTotalizadora"] = (
        df["cCodCategTotal"]
    )


    # ========================================================
    # ÚLTIMA ATUALIZAÇÃO
    # ========================================================

    fuso_v1 = timezone(
        timedelta(hours=-3)
    )

    agora_v1 = (
        datetime.now(timezone.utc)
        .astimezone(fuso_v1)
    )

    df["UltimAtualizacao"] = agora_v1


    # ========================================================
    # DIAS DE ATRASO
    # ========================================================

    hoje_v1 = pd.Timestamp(
        agora_v1.date()
    )

    df["nDiasAtraso"] = df.apply(
        lambda linha: _calcular_dias_atraso(
            linha,
            hoje_v1,
        ),
        axis=1,
    )

    df["nDiasAtraso"] = (
        df["nDiasAtraso"]
        .astype("int64")
    )

    return df


def filtrar_pagamentos(
    pagamentos: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, int]]:

    df = pagamentos.copy()

    estatisticas = {
        "inicial": len(df),
    }


    # ========================================================
    # TRAP
    # ========================================================

    antes = len(df)

    df = df.loc[
        df["cOrigem"].fillna("") != "TRAP"
    ].copy()

    estatisticas["removidos_TRAP"] = (
        antes - len(df)
    )


    # ========================================================
    # CANCELADO
    # ========================================================

    antes = len(df)

    df = df.loc[
        df["cStatus"].fillna("")
        != "CANCELADO"
    ].copy()

    estatisticas[
        "removidos_CANCELADO"
    ] = antes - len(df)


    # ========================================================
    # SOMENTE LIQUIDADOS
    # ========================================================

    antes = len(df)

    df = df.loc[
        df["cLiquidado"].fillna("")
        == "S"
    ].copy()

    estatisticas[
        "removidos_nao_liquidados"
    ] = antes - len(df)


    # ========================================================
    # VALOR NEGATIVO
    # ========================================================

    df["Valor"] = (
        -df["Valor"].abs()
    )


    # ========================================================
    # CAIXINHA
    # ========================================================

    antes = len(df)

    df = df.loc[
        df["nCodCC"]
        != CONTA_EXCLUIDA_PAGAMENTOS
    ].copy()

    estatisticas[
        "removidos_caixinha"
    ] = antes - len(df)


    # ========================================================
    # CATEGORIAS EXCLUÍDAS
    # ========================================================

    antes = len(df)

    df = df.loc[
        ~df["cCodCateg"].isin(
            CATEGORIAS_EXCLUIDAS_PAGAMENTOS
        )
    ].copy()

    estatisticas[
        "removidos_categorias"
    ] = antes - len(df)


    # ========================================================
    # FINAL
    # ========================================================

    estatisticas["final"] = len(df)

    return df.reset_index(drop=True), estatisticas