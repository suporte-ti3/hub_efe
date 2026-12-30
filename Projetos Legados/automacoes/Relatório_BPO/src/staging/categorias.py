from __future__ import annotations

import html

import pandas as pd


COLUNAS_OBRIGATORIAS = [
    "codigo",
    "descricao",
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
    "tipo_categoria",
    "natureza",
    "categoria_superior",
    "codigo_dre",
]


def transformar_categorias(
    raw_categorias: list[dict],
) -> pd.DataFrame:
    """
    Transforma as categorias RAW em STAGING.

    Regra V1:
    - excluir descricao == "<Disponível>"

    Nenhuma outra categoria é removida.
    """

    df = pd.DataFrame(raw_categorias)

    # ------------------------------------------------------------
    # Validar colunas obrigatórias
    # ------------------------------------------------------------

    colunas_ausentes = [
        coluna
        for coluna in COLUNAS_OBRIGATORIAS
        if coluna not in df.columns
    ]

    if colunas_ausentes:
        raise ValueError(
            "Campos obrigatórios ausentes em Categorias: "
            + ", ".join(colunas_ausentes)
        )

    # ------------------------------------------------------------
    # Criar colunas opcionais ausentes
    # ------------------------------------------------------------

    for coluna in COLUNAS_CATEGORIAS:
        if coluna not in df.columns:
            df[coluna] = pd.NA

    # ------------------------------------------------------------
    # Manter apenas as colunas utilizadas
    # ------------------------------------------------------------

    df = df[COLUNAS_CATEGORIAS].copy()

    # ------------------------------------------------------------
    # Tratamento textual
    # ------------------------------------------------------------

    for coluna in COLUNAS_CATEGORIAS:
        df[coluna] = (
            df[coluna]
            .astype("string")
            .map(
                lambda valor: html.unescape(valor)
                if pd.notna(valor)
                else valor
            )
            .str.strip()
        )

    # ------------------------------------------------------------
    # Regra específica da V1
    # ------------------------------------------------------------

    df = df.loc[
        df["descricao"] != "<Disponível>"
    ].copy()

    df = df.reset_index(drop=True)

    return df