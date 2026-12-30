from pathlib import Path

from openpyxl import Workbook


class Output():

    def __init__(self):

        self.df = {'Razao social': [],  # lista com razoes sociais
                   'Situacao cadastral': [],  # lista com situação cadastral
                   'Data_situacao': [],  # lista data da situacao cadastado
                   'Documento': [],  # lista com documentos
                   'Tipo': [],  # se é cnpj ou cpf
                   'Resultado': []  # Resgitra o erro ou Consultado (se sucesso)
                   }

    def get_status(self, response_dict):
        '''
        Captura a situação cadastral do reponse para self.df
        '''
        self.df['Situacao cadastral'].append(response_dict['status']['text'])

    def get_razao_social(self, response_dict):
        '''
        Captura raqzao social do response para self.df
        '''
        self.df['Razao social'].append(response_dict['company']['name'])

    def get_status_date(self, response_dict):
        '''
        Captura a data do status para self.df
        '''
        self.df['Data_situacao'].append(response_dict['statusDate'])

    def get_resultado(self, response_dict):
        '''
        Captura resultado da consulta para self.df

        Regras:
            Se erro na consulta api: Colocar codigo do response e texto
            Se erro por ser cpf:  Colocar Não consultado (CPF)
            Se erro nao esperado: Colocar Exception do traceback
        '''
        if isinstance(response_dict, dict):
            resultado = 'Consultado'
        elif response_dict is False:
            resultado = 'Não consultado (CPF)'
        elif hasattr(response_dict, 'status_code'):
            resultado = f'{response_dict.status_code} - {response_dict.text}'
        elif getattr(response_dict, 'response', None) is not None:
            response = response_dict.response
            resultado = f'{response.status_code} - {response.text}'
        else:
            resultado = str(response_dict)

        self.df['Resultado'].append(resultado)

    def df_to_xslsx(self, name, path):
        '''
        Gera output final em xlsx usando self.df
        '''
        output_path = Path(path) if path is not None else Path.cwd()
        file_name = name if str(name).lower().endswith('.xlsx') else f'{name}.xlsx'
        file_path = output_path / file_name

        workbook = Workbook()
        sheet = workbook.active
        sheet.append(list(self.df.keys()))

        for row in zip(*self.df.values()):
            sheet.append(row)

        workbook.save(file_path)
        workbook.close()
        return file_path
