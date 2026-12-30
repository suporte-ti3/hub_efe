from __future__ import annotations

from datetime import date
from typing import Any

from src.omie.client import OmieClient
from src.omie.pagination import paginate_omie


def carregar_recebimentos(
    client: OmieClient,
    data_inicial: date,
    data_final: date,
) -> list[dict[str, Any]]:
    """
    Carrega os movimentos de natureza R da Omie.

    Camada RAW:
    nenhuma transformação ou filtro financeiro é aplicado.
    """

    return paginate_omie(
        client=client,
        endpoint="financas/mf",
        call="ListarMovimentos",
        params={
            "cNatureza": "R",
            "cExibirDepartamentos": "S",
            "dDtPagtoDe": data_inicial.strftime("%d/%m/%Y"),
            "dDtPagtoAte": data_final.strftime("%d/%m/%Y"),
        },
        data_key="movimentos",
        page_param="nPagina",
        page_size_param="nRegPorPagina",
        total_pages_key="nTotPaginas",
    )