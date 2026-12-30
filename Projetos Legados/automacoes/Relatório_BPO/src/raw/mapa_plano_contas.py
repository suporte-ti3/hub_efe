from __future__ import annotations

import pandas as pd


def carregar_mapa_plano_contas(
    caminho_arquivo: str,
) -> pd.DataFrame:
    """
    Carrega o mapa manual de categorias da V1.

    Nenhuma transformação financeira é aplicada aqui.
    """

    return pd.read_excel(
        caminho_arquivo,
        sheet_name="mapaPlanoContas",
    )