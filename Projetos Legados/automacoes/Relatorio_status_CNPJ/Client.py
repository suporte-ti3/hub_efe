import time

import requests

from Config import TIMEOT, TRY_AGAIN


class Client():
    def __init__(self, url):
        self.url = url

    def chamar_api(self, url, cnpj):
        '''
        Chama api e devolve response
        '''
        return requests.get(f'{url}{cnpj}')

    def verify_response(self, response, cnpj):
        '''
        Trata 429 com retry e deixa o codigo andar se for 200

        Se for qqr outro erro ele joga para retry

        retorna true se for 200

        retorna o retorno do retry (pode ser erro ou true)
        '''
        if response.status_code == 200:
            return response

        print(
        f'Erro na primeira tentativa: '
        f'{response.status_code} - {response.text}'
        )

        return self.retry(cnpj, TIMEOT, TRY_AGAIN)

    def retry(self, cnpj, timeout, try_again):
        '''
        Marca o inicio de um cronometro, e de 10 em 10 segundos tenta dnv, até dar o tempo em segundos do timeout
        429 ele tenta até o timeout

        qqr outro erro ele tenta TRY_AGAIN vezes se nao for, retorna o erro

        retorna true se o response for 200
        raise em erro se subir erro
        '''
        start_time = time.monotonic()
        attempts = 0
        time.sleep(10)


        while True:
            print('Tentando novamente...')
            response = self.chamar_api(self.url, cnpj)

            if response.status_code == 200:
                print('Dados recuperados na nova tentativa.')
                return response

            print(f'Erro: {response.status_code} - {response.text}')
            if response.status_code == 429:
                end_time = time.monotonic()
                diff = end_time - start_time
                if diff >= timeout:
                    print(f'Tempo limite de {timeout} segundos atingido.')
                    response.raise_for_status()

                print(f'Tentando por mais: {timeout - diff:.0f} segundos')
                time.sleep(10)
                continue

            attempts += 1
            print(
                f'Erro diferente de 429. Tentativa '
                f'{attempts} de {try_again}.'
            )
            if attempts >= try_again:
                response.raise_for_status()

            time.sleep(10)

    def json_response(self, response):
        '''
        Devolve o json|dict da response 200
        '''
        return response.json()
