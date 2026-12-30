from __future__ import annotations

from typing import Any

from src.omie.client import OmieClient
from src.omie.pagination import paginate_omie


def carregar_clientes(
    client: OmieClient,
) -> list[dict[str, Any]]:
    """
    Carrega todos os clientes da API Omie.

    Esta função representa a camada RAW.
    Os dados são retornados praticamente como recebidos da API,
    sem aplicar regras de negócio.
    """

    return paginate_omie(
        client=client,
        endpoint="geral/clientes",
        call="ListarClientes",
        params={
            "apenas_importado_api": "N",
        },
        data_key="clientes_cadastro",
    )