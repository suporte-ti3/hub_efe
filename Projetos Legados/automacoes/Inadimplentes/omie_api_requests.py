import requests

BASE_URL = 'https://app.omie.com.br/api/v1/' #'financas/pesquisartitulos/'

class OmieFinancas:

    def __init__(self, app_key, app_secret):
        self.module_url = BASE_URL + 'financas/'

        self.app_key = app_key
        self.app_secret = app_secret

        self.registros_por_pagina = 100

    def listar_contas_receber(self, apenas_titulos_em_aberto='', status='', conta_corrente=None):

        call = 'ListarContasReceber'
        url = self.module_url + 'contareceber/'

        param = {
            "pagina": 1,
            "registros_por_pagina": self.registros_por_pagina,
            "filtrar_apenas_titulos_em_aberto": apenas_titulos_em_aberto,
            "filtrar_por_status": status,
            'filtrar_conta_corrente': conta_corrente
        }

        payload = {
            'call': call,
            'app_key': self.app_key,
            'app_secret': self.app_secret,
            'param':[param]
        }

        data = []

        data.extend

        while True:
            response = requests.post(url, json=payload)

            if response.status_code==200:

                data.extend(response.json().get('conta_receber_cadastro', []))
                pages = response.json().get('total_de_paginas', 0)

                if pages<=1 or param['pagina']==pages:
                    break
                else:
                    param['pagina'] +=1

            else:
                raise RuntimeError(response.json().get('faultstring', 'Erro desconhecido'))

        return data
    
    def obter_url_boleto(self, cod_titulo):
        call = 'ObterURLBoleto'
        url = self.module_url + 'pesquisartitulos/'

        param = {
            "nCodTitulo": cod_titulo,
        }

        payload = {
            'call': call,
            'app_key': self.app_key,
            'app_secret': self.app_secret,
            'param':[param]
        }

        response = requests.post(url, json=payload)

        if response.status_code==200:

            data = response.json().get('cLinkBoleto', '')

        else:
            raise RuntimeError(response.json().get('faultstring', 'Erro desconhecido'))

        return data
            
class OmieGeral:

    def __init__(self, app_key, app_secret):
        self.module_url = BASE_URL + 'geral/'

        self.app_key = app_key
        self.app_secret = app_secret

        self.registros_por_pagina = 100

    def listar_clientes(self):
        call = 'ListarClientes'
        url = self.module_url + 'clientes/'

        param = {
            "pagina": 1,
            "registros_por_pagina": self.registros_por_pagina,
        }

        payload = {
            'call': call,
            'app_key': self.app_key,
            'app_secret': self.app_secret,
            'param':[param]
        }

        data = []

        data.extend

        while True:
            response = requests.post(url, json=payload)

            if response.status_code==200:

                data.extend(response.json().get('clientes_cadastro', []))
                pages = response.json().get('total_de_paginas', 0)

                if pages<=1 or param['pagina']==pages:
                    break
                else:
                    param['pagina'] +=1

            else:
                raise RuntimeError(response.json().get('faultstring', 'Erro desconhecido'))

        return data
    
class OmieContratos:

    def __init__(self, app_key, app_secret):
        self.module_url = BASE_URL + 'servicos/'

        self.app_key = app_key
        self.app_secret = app_secret

        self.registros_por_pagina = 100

    def listar_contratos(self):
        call = 'ListarContratos'
        url = self.module_url + 'contrato/'

        param = {
            "pagina": 1,
            "registros_por_pagina": self.registros_por_pagina,
            "apenas_importado_api": "N"
        }

        payload = {
            'call': call,
            'app_key': self.app_key,
            'app_secret': self.app_secret,
            'param':[param]
        }

        data = []

        data.extend

        while True:
            response = requests.post(url, json=payload)

            if response.status_code==200:

                data.extend(response.json().get('contratoCadastro', []))
                pages = response.json().get('total_de_paginas', 0)

                if pages<=1 or param['pagina']==pages:
                    break
                else:
                    param['pagina'] +=1

            else:
                raise RuntimeError(response.json().get('faultstring', 'Erro desconhecido'))

        return data