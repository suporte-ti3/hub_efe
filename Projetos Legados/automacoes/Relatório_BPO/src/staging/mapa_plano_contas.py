from __future__ import annotations

import pandas as pd


COLUNAS_MAPA = [
    "codigoCategoriaOmie",
    "codigoPC",
    "DescriçãoOmie",
    "descriçãoPC",
]


def transformar_mapa_plano_contas(
    raw_mapa: pd.DataFrame,
) -> pd.DataFrame:
    """
    Prepara o mapa de plano de contas da V1.

    As colunas auxiliares existentes na planilha
    não são trazidas para o staging.
    """

    colunas_ausentes = [
        coluna
        for coluna in COLUNAS_MAPA
        if coluna not in raw_mapa.columns
    ]

    if colunas_ausentes:
        raise ValueError(
            "Colunas ausentes em mapaPlanoContas: "
            f"{colunas_ausentes}"
        )

    df = raw_mapa[
        COLUNAS_MAPA
    ].copy()

    df["codigoCategoriaOmie"] = (
        df["codigoCategoriaOmie"]
        .astype("string")
        .str.strip()
    )

    df["DescriçãoOmie"] = (
        df["DescriçãoOmie"]
        .astype("string")
        .str.strip()
    )

    df["descriçãoPC"] = (
        df["descriçãoPC"]
        .astype("string")
        .str.strip()
    )

    df["codigoPC"] = pd.to_numeric(
        df["codigoPC"],
        errors="coerce",
    )

    return df.reset_index(drop=True)