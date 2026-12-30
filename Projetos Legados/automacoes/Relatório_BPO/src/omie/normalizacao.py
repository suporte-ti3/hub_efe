from __future__ import annotations

from numbers import Integral, Real

import pandas as pd


def normalizar_codigo_omie(
    valor,
):
    """
    Normaliza identificadores numéricos internos da Omie
    para texto, sem o '.0' introduzido pelo pandas.

    Exemplos:
        3070951062       -> "3070951062"
        3070951062.0     -> "3070951062"
        "3070951062.0"   -> "3070951062"
        "3070951062"     -> "3070951062"
        None             -> <NA>
    """

    if pd.isna(valor):
        return pd.NA

    # Inteiro
    if (
        isinstance(valor, Integral)
        and not isinstance(valor, bool)
    ):
        return str(
            int(valor)
        )

    # Float que na realidade representa um inteiro
    if (
        isinstance(valor, Real)
        and not isinstance(valor, bool)
    ):
        numero = float(valor)

        if numero.is_integer():
            return str(
                int(numero)
            )

    texto = str(valor).strip()

    if texto == "":
        return pd.NA

    # Caso o valor já tenha virado texto:
    # "3070951062.0"
    if (
        texto.endswith(".0")
        and texto[:-2].lstrip("+-").isdigit()
    ):
        return texto[:-2]

    return texto


def normalizar_coluna_codigo_omie(
    serie: pd.Series,
) -> pd.Series:
    """
    Aplica a normalização em uma coluna inteira.
    """

    return (
        serie
        .map(normalizar_codigo_omie)
        .astype("string")
    )