from pandas import json_normalize
import pandas as pd
from omie_api_requests import OmieContratos, OmieGeral
import argparse

# if __name__ == '__main__':
#     parser = argparse.ArgumentParser(description="Gera em excel a lista de contas a receber em atraso com vencimento nas datas selecionadas")
#     parser.add_argument("--vencimento_de", type=str, help="Data inicial de vencimentoda conta a receber.", default="")
#     parser.add_argument("--vencimento_ate", type=str, help="Data final de vencimento da conta a receber.", default="")
    
#     args = parser.parse_args()

#     print('Iniciando... Aguarde a mensagem de termino.')

APP_KEY = '499735833597'
APP_SECRET = 'b98e738d3f91af2cbfef7d9f1b082a64'

#     omie = OmieFinancas(APP_KEY, APP_SECRET)
#     data = omie.listar_contas_receber(apenas_titulos_em_aberto='S',
#                                         status='ATRASADO', conta_corrente=1734295006)

#     contas_receber = json_normalize(data, max_level=1)

    # extracts = contas_receber['codigo_categoria'].isna()
    # extracts = contas_receber.loc[extracts, 'categorias'].apply(lambda s: s[0]['codigo_categoria'])
    # contas_receber['codigo_categoria'] = contas_receber['codigo_categoria'].fillna(extracts)
    # contas_receber = contas_receber.drop(columns=['categorias'])

    # contas_receber = contas_receber[~contas_receber['codigo_categoria'].str.contains(r'1.02')]

omie_geral = OmieGeral(APP_KEY, APP_SECRET)
data = omie_geral.listar_clientes()

clientes = json_normalize(data, max_level=1)
columns= ['codigo_cliente_omie', 'nome_fantasia', 'razao_social', 
            'contato', 'telefone1_ddd', 'telefone1_numero', 'email', 'telefone2_ddd', 'telefone2_numero']
clientes = clientes[columns]
clientes['contato'] = clientes['contato'].str.title()
clientes['contato_nome'] = clientes['contato'].str.split(' ').str[0]

clientes.to_excel('clientes.xlsx', index=False)

omie_contratos = OmieContratos(APP_KEY, APP_SECRET)
data = omie_contratos.listar_contratos()

contratos = json_normalize(data, max_level=1)
contratos["cabecalho.dVigFinal"] = pd.to_datetime(
    contratos["cabecalho.dVigFinal"],
    dayfirst=True,
    errors="coerce"
)
contratos = contratos[contratos["cabecalho.dVigFinal"] >= pd.Timestamp.now().normalize()]
contratos = contratos[contratos["cabecalho.cCodSit"].astype(str) == "10"]
contratos = contratos.drop_duplicates(subset=["cabecalho.nCodCtr"], keep="first")
columns = [
    "cabecalho.nCodCtr",
    "cabecalho.nCodCli"]

contratos = contratos[columns]
contratos.to_excel('contratos.xlsx', index=False)