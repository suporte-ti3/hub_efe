import requests
import math
import pandas as pd

class OnvioRequests:
    '''
    OnvioRequests
    =====
    Classe para extração de dados páginados de APIs do Onvio.

    **Args:**
        **params_count** = Dicionário de parâmetros da API para cálculo de solicitações
        **params** = Dicionário de parâmetros da API para recuperação do Dataframe
        **base_url** = Url/endpoint da API a ser chamada

    **Returns:**
        **Dataframe:** Dataframe de solicitações do assunto solicitado

    **Raises:**
        **None:** Se não obtiver resultados ou solicitações
    '''
    def __init__(self, token):
        self.token = token
        self.headers = {"authorization": token}

    def acquire_response(self, base_url, params):
        response = requests.get(url=base_url, params=params, headers=self.headers, timeout=30)  # ← adicionado
        try:
            data = response.json()
        except Exception:
            return None
        total_items = data.get("totalItems", 0)
        if total_items != 0:
            items_per_page = 100
            total_pages = math.ceil(total_items / items_per_page)
            all_tickets = []
            return total_pages, items_per_page, all_tickets
        else:
            return None

    def tickets_download(self, total_pages, params, items_per_page, base_url, all_tickets):
        params = params.copy()
        for page in range(1, total_pages + 1):
            params["pageIndex"] = page
            params["startIndex"] = (page - 1) * items_per_page
            
            resp = requests.get(base_url, params=params, headers=self.headers, timeout=30)  # ← adicionado
            page_data = resp.json()
            
            items = page_data.get("items", [])
            all_tickets.extend(items)

        return all_tickets

    def dataframe_json(self, params_count, params, base_url):
        result = self.acquire_response(base_url, params_count)

        if result is not None:
            total_pages, items_per_page, all_tickets = result
            
            all_tickets = self.tickets_download(total_pages, params, items_per_page, base_url, all_tickets)

            if len(all_tickets) > 0:
                return pd.DataFrame(all_tickets)
            else:
                return None
        else:
            return None