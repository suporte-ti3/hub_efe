from __future__ import annotations

from datetime import date
from typing import Any

from src.omie.client import OmieClient
from src.omie.pagination import paginate_omie


def carregar_faturamento(
    client: OmieClient,
    data_inicial: date,
    data_final: date,
) -> list[dict[str, Any]]:
    """
    Carrega movimentos de recebimento considerando
    o período pela DATA DE EMISSÃO.

    Equivalente à consulta ListarFaturamento da V1.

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
            "dDtEmisDe": data_inicial.strftime("%d/%m/%Y"),
            "dDtEmisAte": data_final.strftime("%d/%m/%Y"),
        },
        data_key="movimentos",
        page_param="nPagina",
        page_size_param="nRegPorPagina",
        total_pages_key="nTotPaginas",
    )