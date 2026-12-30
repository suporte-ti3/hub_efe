from __future__ import annotations

import html

import pandas as pd


COLUNAS_OBRIGATORIAS = [
    "nCodCC",
    "descricao",
]


COLUNAS_CONTAS_CORRENTES = [
    "nCodCC",
    "cCodCCInt",
    "descricao",
    "saldo_inicial",
    "tipo",
    "tipo_conta_corrente",
    "nao_fluxo",
    "nao_resumo",
    "inativo",
]


def transformar_contas_correntes(
    raw_contas_correntes: list[dict],
) -> pd.DataFrame:
    """
    Transforma Contas Correntes RAW em STAGING.

    Regra V1:
    - excluir descricao == "Caixinha"

    A conta continua preservada na camada RAW.
    """

    df = pd.DataFrame(raw_contas_correntes)

    # ------------------------------------------------------------
    # Validar campos essenciais
    # ------------------------------------------------------------

    colunas_ausentes = [
        coluna
        for coluna in COLUNAS_OBRIGATORIAS
        if coluna not in df.columns
    ]

    if colunas_ausentes:
        raise ValueError(
            "Campos obrigatórios ausentes em Contas Correntes: "
            + ", ".join(colunas_ausentes)
        )

    # ------------------------------------------------------------
    # Criar campos opcionais ausentes
    # ------------------------------------------------------------

    for coluna in COLUNAS_CONTAS_CORRENTES:
        if coluna not in df.columns:
            df[coluna] = pd.NA

    # ------------------------------------------------------------
    # Selecionar campos utilizados pelo projeto
    # ------------------------------------------------------------

    df = df[COLUNAS_CONTAS_CORRENTES].copy()

    # ------------------------------------------------------------
    # Chaves como texto
    # ------------------------------------------------------------

    df["nCodCC"] = (
        df["nCodCC"]
        .astype("string")
        .str.strip()
    )

    df["cCodCCInt"] = (
        df["cCodCCInt"]
        .astype("string")
        .str.strip()
    )

    # ------------------------------------------------------------
    # Descrição
    # ------------------------------------------------------------

    df["descricao"] = (
        df["descricao"]
        .astype("string")
        .map(
            lambda valor: html.unescape(valor)
            if pd.notna(valor)
            else valor
        )
        .str.strip()
    )

    # ------------------------------------------------------------
    # Demais campos textuais
    # ------------------------------------------------------------

    colunas_textuais = [
        "tipo",
        "tipo_conta_corrente",
        "nao_fluxo",
        "nao_resumo",
        "inativo",
    ]

    for coluna in colunas_textuais:
        df[coluna] = (
            df[coluna]
            .astype("string")
            .str.strip()
        )

    # ------------------------------------------------------------
    # Campo numérico
    # ------------------------------------------------------------

    df["saldo_inicial"] = pd.to_numeric(
        df["saldo_inicial"],
        errors="coerce",
    )

    # ------------------------------------------------------------
    # Regra V1
    # ------------------------------------------------------------

    df = df.loc[
        df["descricao"] != "Caixinha"
    ].copy()

    df = df.reset_index(drop=True)

    return df