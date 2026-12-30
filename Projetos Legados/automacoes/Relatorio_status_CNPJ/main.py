from Client import Client
from Config import (NAME_OUTPUT,
                    PATH,
                    URL_BASE,
                    column_name,
                    sheet_name,
                    workbook_path)
from Excel import Excel
from Output import Output
from utils import pont_remove_document, verify_cnpj_cpf, remove_duplicates


#1 usa a classe excel de excel.py para capturar a lista de cnpjs
        #Nome da coluna, da aba e caminho para a planilha em config.py
print('Abrindo Excel...')
excel = Excel(workbook_path)
xlsx = excel.open_xlsx(workbook_path)
sheet = excel.open_sheet(sheet_name, xlsx)
print('Coletando documentos...')
documents = excel.get_list_by_colum(column_name, xlsx, sheet)
documents = remove_duplicates(documents)
print('Fechando Excel...')
excel.close_xlsx()

#2 usa a função pont_remove_document para transformar a lista de cnpjs vindas do xlsx
print('Formatando documentos...')
documents = [pont_remove_document(document) for document in documents]

#3 usa a classe client de client.py para chamar a api, fazer retry se necessario
    #e retornar json do response
client = Client(URL_BASE)
responses = []
print('Iniciando chamadas à API...')
for document in documents:
    print(f'Consultando: {document}')
    try:
        is_cnpj = verify_cnpj_cpf(document)
        if not is_cnpj:
            print('Consulta ignorada: o documento é um CPF.')
            responses.append(False)
            continue

        response = client.chamar_api(URL_BASE, document)
        response = client.verify_response(response, document)
        responses.append(client.json_response(response))
        print('Dados recuperados com sucesso!')
    except Exception as error:
        print(f'Não foi possível consultar {document}: {error}')
        responses.append(error)

#4 usa a classe Output de output.py para coletar dados do json e gerar xlsx de resposta.
    #para verificar cnpj e cpf para o campo Resultado do self.df da classe, usar a função
        # verify_cnpj_cpf de utils.py
output = Output()

print('Montando Excel de saída...')
for document, response in zip(documents, responses):
    print(f'Adicionando dados referentes ao documento: {document}')
    output.df['Documento'].append(document)

    try:
        is_cnpj = verify_cnpj_cpf(document)
        output.df['Tipo'].append('CNPJ' if is_cnpj else 'CPF')
    except Exception:
        print(f'Não foi possível identificar o tipo do documento: {document}')
        output.df['Tipo'].append(None)

    if isinstance(response, dict):
        try:
            output.get_razao_social(response)
            output.get_status(response)
            output.get_status_date(response)
        except Exception as error:
            print(f'Não foi possível extrair os dados de {document}: {error}')
            response = error

    if len(output.df['Razao social']) < len(output.df['Documento']):
        output.df['Razao social'].append(None)
    if len(output.df['Situacao cadastral']) < len(output.df['Documento']):
        output.df['Situacao cadastral'].append(None)
    if len(output.df['Data_situacao']) < len(output.df['Documento']):
        output.df['Data_situacao'].append(None)

    output.get_resultado(response)

print('Exportando Excel...')
file_path = output.df_to_xslsx(NAME_OUTPUT, PATH)
print(f'Finalizado! Arquivo salvo em: {file_path}')
