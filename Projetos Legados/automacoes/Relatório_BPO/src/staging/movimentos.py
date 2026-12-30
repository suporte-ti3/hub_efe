from __future__ import annotations

from typing import Any

import pandas as pd

from src.omie.normalizacao import (
    normalizar_coluna_codigo_omie,
)


def expandir_movimentos(
    raw_movimentos: list[dict[str, Any]],
) -> pd.DataFrame:
    """
    Expande a estrutura retornada por ListarMovimentos.

    Une:
    - detalhes;
    - resumo;

    E expande:
    - categorias/rateios.

    Movimentos sem rateio continuam existindo.
    """

    linhas: list[dict[str, Any]] = []

    for movimento in raw_movimentos:

        detalhes = movimento.get("detalhes") or {}
        resumo = movimento.get("resumo") or {}

        categorias = movimento.get("categorias")
        departamentos = movimento.get("departamentos")

        if not isinstance(detalhes, dict):
            detalhes = {}

        if not isinstance(resumo, dict):
            resumo = {}

        # --------------------------------------------------------
        # Categoria original presente em detalhes
        # --------------------------------------------------------

        categoria_principal = detalhes.get(
            "cCodCateg"
        )

        # --------------------------------------------------------
        # Movimento sem rateio
        # --------------------------------------------------------

        if (
            not isinstance(categorias, list)
            or len(categorias) == 0
        ):

            linha = {
                **detalhes,
                **resumo,
            }

            linha["cCodCategPrincipal"] = (
                categoria_principal
            )

            linha["cCodCategRateio"] = None

            linha["cCodCategEfetiva"] = (
                categoria_principal
            )

            linha["PercentualRateio"] = None
            linha["nDistrValor"] = None
            linha["nValorFixo"] = None

            linha["DepartamentosRaw"] = (
                departamentos
            )

            linhas.append(
                linha
            )

            continue

        # --------------------------------------------------------
        # Movimento com rateio
        # --------------------------------------------------------

        for categoria_rateio in categorias:

            if not isinstance(
                categoria_rateio,
                dict,
            ):
                continue

            categoria_rateada = (
                categoria_rateio.get(
                    "cCodCateg"
                )
            )

            linha = {
                **detalhes,
                **resumo,
            }

            linha["cCodCategPrincipal"] = (
                categoria_principal
            )

            linha["cCodCategRateio"] = (
                categoria_rateada
            )

            linha["cCodCategEfetiva"] = (
                categoria_rateada
                if categoria_rateada
                else categoria_principal
            )

            linha["PercentualRateio"] = (
                categoria_rateio.get(
                    "nDistrPercentual"
                )
            )

            linha["nDistrValor"] = (
                categoria_rateio.get(
                    "nDistrValor"
                )
            )

            linha["nValorFixo"] = (
                categoria_rateio.get(
                    "nValorFixo"
                )
            )

            linha["DepartamentosRaw"] = (
                departamentos
            )

            linhas.append(
                linha
            )

    # ========================================================
    # DATAFRAME
    # ========================================================

    df = pd.DataFrame(
        linhas
    )

    # ========================================================
    # NORMALIZAÇÃO DOS IDENTIFICADORES OMIE
    # ========================================================

    colunas_codigo = [
        "nCodTitulo",
        "nCodCliente",
        "nCodCC",
        "nCodNF",
        "nCodOS",
        "nCodBaixa",
        "nCodMovCC",
        "nCodMovCCRepet",
        "nCodCtr",
        "nCodTitRepet",
    ]

    for coluna in colunas_codigo:

        if coluna in df.columns:

            df[coluna] = (
                normalizar_coluna_codigo_omie(
                    df[coluna]
                )
            )

    return df


def calcular_valor_base(
    linha: pd.Series,
) -> float | None:
    """
    Regra V1 compartilhada entre
    recebimentos e pagamentos.
    """

    if linha.get("cLiquidado") == "N":
        return linha.get(
            "nValAberto"
        )

    if linha.get("cStatus") == "PREVISAO":
        return linha.get(
            "nValorTitulo"
        )

    return linha.get(
        "nValPago"
    )


def calcular_valor(
    linha: pd.Series,
) -> float | None:
    """
    Aplica rateio percentual sobre ValorBase.
    """

    valor_base = linha.get(
        "ValorBase"
    )

    percentual = linha.get(
        "PercentualRateio"
    )

    if pd.isna(valor_base):
        return None

    if pd.notna(percentual):

        return round(
            valor_base
            * percentual
            / 100,
            2,
        )

    return valor_base