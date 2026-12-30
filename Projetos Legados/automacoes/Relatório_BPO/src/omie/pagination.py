from __future__ import annotations

import logging
from typing import Any

from src.config import OMIE_REGISTROS_POR_PAGINA
from src.omie.client import OmieClient, OmieRequestError


logger = logging.getLogger(__name__)


def paginate_omie(
    client: OmieClient,
    endpoint: str,
    call: str,
    params: dict[str, Any],
    data_key: str,
    page_param: str = "pagina",
    page_size_param: str = "registros_por_pagina",
    total_pages_key: str = "total_de_paginas",
) -> list[dict[str, Any]]:
    """
    Consulta todas as páginas de um método da API Omie.

    Parameters
    ----------
    client:
        Cliente Omie já criado e reutilizado pela execução.

    endpoint:
        Endpoint da API.

    call:
        Método Omie chamado.

    params:
        Parâmetros específicos da consulta.

    data_key:
        Nome da chave da resposta que contém os registros.

    page_param:
        Nome do parâmetro utilizado pela API para indicar a página.

    page_size_param:
        Nome do parâmetro utilizado para quantidade de registros por página.

    total_pages_key:
        Nome do campo da resposta que informa o total de páginas.

    Returns
    -------
    list[dict[str, Any]]
        Lista contendo todos os registros retornados pela API.
    """

    current_page = 1

    all_records: list[dict[str, Any]] = []

    total_pages: int | None = None

    while total_pages is None or current_page <= total_pages:

        page_params = params.copy()

        page_params[page_param] = current_page
        page_params[page_size_param] = OMIE_REGISTROS_POR_PAGINA

        logger.info(
            "Consultando Omie: call=%s página=%s",
            call,
            current_page,
        )

        response = client.request(
            endpoint=endpoint,
            call=call,
            params=page_params,
        )

        if not isinstance(response, dict):
            raise OmieRequestError(
                f"Resposta inesperada da Omie em {call}: "
                "era esperado um objeto JSON."
            )

        records = response.get(data_key)

        if records is None:
            records = []

        if not isinstance(records, list):
            raise OmieRequestError(
                f"A chave '{data_key}' retornada por {call} "
                "não contém uma lista."
            )

        all_records.extend(records)

        if total_pages is None:

            raw_total_pages = response.get(total_pages_key)

            if raw_total_pages is None:
                raise OmieRequestError(
                    f"A resposta de {call} não contém "
                    f"'{total_pages_key}'."
                )

            try:
                total_pages = int(raw_total_pages)

            except (TypeError, ValueError) as exc:
                raise OmieRequestError(
                    f"Valor inválido para '{total_pages_key}' "
                    f"em {call}: {raw_total_pages!r}"
                ) from exc

            logger.info(
                "Omie: call=%s total_paginas=%s",
                call,
                total_pages,
            )

        logger.info(
            "Omie: call=%s página=%s/%s registros_pagina=%s "
            "registros_acumulados=%s",
            call,
            current_page,
            total_pages,
            len(records),
            len(all_records),
        )

        current_page += 1

    return all_records 