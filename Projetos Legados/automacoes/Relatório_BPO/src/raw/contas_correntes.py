from __future__ import annotations

from typing import Any

from src.omie.client import OmieClient
from src.omie.pagination import paginate_omie


def carregar_contas_correntes(
    client: OmieClient,
) -> list[dict[str, Any]]:
    """
    Carrega todas as contas correntes cadastradas na Omie.

    Camada RAW:
    nenhum filtro ou transformação é aplicado.
    """

    return paginate_omie(
        client=client,
        endpoint="geral/contacorrente",
        call="ListarContasCorrentes",
        params={},
        data_key="ListarContasCorrentes",
    )