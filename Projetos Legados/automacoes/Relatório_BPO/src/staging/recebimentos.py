from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pandas as pd

from src.staging.movimentos import (
    calcular_valor,
    calcular_valor_base,
)


CATEGORIAS_EXCLUIDAS_RECEBIMENTOS = {
    "1.01.99",
    "1.04.02",
}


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
    Reproduz a regra da V1 para preenchimento
    de dDtCredito em Recebimentos.

    A regra só entra em ação quando
    dDtCredito está vazio.
    """

    data_credito = linha.get("dDtCredito")

    # Se já existe uma data de crédito,
    # a V1 preserva o valor.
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

    if status == "RECEBIDO":
        return data_pagamento

    if pd.notna(data_pagamento):
        return data_pagamento

    return data_vencimento


def _calcular_dias_atraso(
    linha: pd.Series,
    hoje: pd.Timestamp,
):
    """
    Reproduz exatamente o comportamento
    efetivo da V1.

    A V1 possui:

        if ATRASADO ...
        else if ATRASADO ...

    O segundo teste nunca pode ser executado.

    Portanto:

        ATRASADO -> hoje - vencimento
        demais    -> null
    """

    if linha.get("cStatus") != "ATRASADO":
        return pd.NA

    data_vencimento = linha.get("dDtVenc")

    if pd.isna(data_vencimento):
        return pd.NA

    return int(
        (
            hoje
            - data_vencimento.normalize()
        ).days
    )


def preparar_recebimentos(
    stg_recebimentos_base: pd.DataFrame,
) -> pd.DataFrame:

    df = stg_recebimentos_base.copy()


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
    # DATA DE CRÉDITO
    # ========================================================

    df["dDtCredito"] = df.apply(
        _calcular_data_credito,
        axis=1,
    )


    # ========================================================
    # CATEGORIA EFETIVA
    # ========================================================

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

    # Mantemos também nosso nome interno.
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

    # Int64 do pandas aceita inteiro + NA.
    # É o equivalente adequado ao Int64.Type
    # nullable do Power Query.
    df["nDiasAtraso"] = (
        df["nDiasAtraso"]
        .astype("Int64")
    )

    return df


def filtrar_recebimentos(
    recebimentos: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, int]]:

    df = recebimentos.copy()

    estatisticas = {
        "inicial": len(df),
    }


    # ========================================================
    # TRAR
    # ========================================================

    antes = len(df)

    df = df.loc[
        df["cOrigem"].fillna("")
        != "TRAR"
    ].copy()

    estatisticas[
        "removidos_TRAR"
    ] = antes - len(df)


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
    # REMOVE LIQUIDADOS
    # ========================================================

    antes = len(df)

    df = df.loc[
        df["cLiquidado"].fillna("")
        != "S"
    ].copy()

    estatisticas[
        "removidos_LIQUIDADO_S"
    ] = antes - len(df)


    # ========================================================
    # CATEGORIAS EXCLUÍDAS
    # ========================================================

    antes = len(df)

    df = df.loc[
        ~df["cCodCateg"].isin(
            CATEGORIAS_EXCLUIDAS_RECEBIMENTOS
        )
    ].copy()

    estatisticas[
        "removidos_categorias"
    ] = antes - len(df)


    # ========================================================
    # FINAL
    # ========================================================

    estatisticas["final"] = len(df)

    return (
        df.reset_index(drop=True),
        estatisticas,
    )