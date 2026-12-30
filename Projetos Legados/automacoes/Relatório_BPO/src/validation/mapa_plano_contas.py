from __future__ import annotations

import pandas as pd


class MapaPlanoContasValidationError(Exception):
    pass


def validar_mapa_plano_contas(
    mapa: pd.DataFrame,
) -> None:

    codigos_validos = mapa[
        "codigoCategoriaOmie"
    ].dropna()

    duplicados = (
        codigos_validos[
            codigos_validos.duplicated(
                keep=False
            )
        ]
        .sort_values()
    )

    if not duplicados.empty:
        raise MapaPlanoContasValidationError(
            "Existem categorias Omie duplicadas "
            "no mapaPlanoContas: "
            f"{duplicados.unique().tolist()}"
        )