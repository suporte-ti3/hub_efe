from __future__ import annotations

from typing import Any

from src.omie.client import OmieClient
from src.omie.pagination import paginate_omie


def carregar_categorias(
    client: OmieClient,
) -> list[dict[str, Any]]:
    """
    Carrega todas as categorias cadastradas na Omie.

    Camada RAW:
    nenhuma regra financeira é aplicada aqui.
    """

    return paginate_omie(
        client=client,
        endpoint="geral/categorias",
        call="ListarCategorias",
        params={},
        data_key="categoria_cadastro",
    )