import requests


ONVIO_CLIENTS_SEARCH_URL = (
    "https://onvio.com.br/api/core/v3/companies/"
    "C7D4E7E6DD3D471C837C8AB80D2AA44B/clients/search"
)


def to_correct(token, code, clients_path=None):
    """Consulta o ID no Onvio sem alterar a base corporativa."""
    codigo = str(code or "").strip()
    if not codigo:
        return None

    headers = {"Authorization": token}
    payload = {
        "excludeCount": True,
        "expand": "primaryContactExpanded",
        "filterSearchSort": {
            "orderBy": "name asc",
            "search": codigo,
        },
        "frp": "Onvio.StaffStorage",
        "pagingDataRequest": {
            "itemsPerPage": 25,
            "pageIndex": 1,
        },
    }

    response = requests.post(
        ONVIO_CLIENTS_SEARCH_URL,
        json=payload,
        headers=headers,
        timeout=30,
    )
    response.raise_for_status()

    data = response.json()
    items = data.get("items", []) if isinstance(data, dict) else []

    client_id = next(
        (
            item.get("id")
            for item in items
            if str(item.get("code", "")).strip() == codigo
            and item.get("id")
        ),
        None,
    )
    if not client_id:
        return None


    return client_id
