import pandas as pd
import functions
import os
import datetime

class Process:
    def __init__(self, base_path=None, year: int=None, month: int=None, client_base=None, column_base='Código da Domínio', column_name='Pasta', data_file=r'Z:\Comum\TI\Automações - Auxiliares\Pastas Clientes\Clientes Ativos.xlsx'):
        now = datetime.datetime.now()
        downloads = os.path.join(os.path.expanduser("~"), "Downloads")
        self.base_path = base_path if base_path is not None else downloads
        self.files = [f for f in os.listdir(self.base_path) if not (f.startswith('Relatorio') or f.startswith('Relatório'))]
        self.year = year if year is not None else now.year
        self.month = f'{month if month is not None else now.month:02d}'
        self.client_base = r'Z:\Comum\Clientes' if client_base is None else client_base
        self.column_base = column_base
        self.column_name = column_name
        self.df = pd.read_excel(data_file, sheet_name='Ativos')

    def process(self, file, prefix_file, char, sep, pos, doc_name, count):
        if not file.startswith(prefix_file) or not file.endswith(f'{self.month}{self.year}.pdf'):
            return count

        code = int(functions.separate(file, char, sep, pos))
        result = functions.locate(code, self.column_base, self.column_name, self.df)
        path = functions.make_path(self.client_base, result, doc_name, self.year, self.month)
        if path is not None:
            file_path = os.path.join(self.base_path, file)
            count = functions.move_files(path, file_path, count)

        return count

    def run(self):
        counter = 0
        for file in self.files:
            counter = self.process(file, 'DAS - API Integra Contador - Empresa', ' ', ',', 7, 'GUIAS IMPOSTOS REQUERIMENTOS', counter)
            counter = self.process(file, 'Declaração Mensal_Recibo DAS - API Integra Contador - Empresa', ' ', ',', 9, 'GUIAS IMPOSTOS REQUERIMENTOS', counter)
            counter = self.process(file, 'Anexo', '_', ',', 1, 'GUIAS IMPOSTOS REQUERIMENTOS', counter)
            counter = self.process(file, 'Memória de cálculo', '_', ',', 1, 'GUIAS IMPOSTOS REQUERIMENTOS', counter)
            counter = self.process(file, 'Simples Nacional', '_', ',', 1, 'GUIAS IMPOSTOS REQUERIMENTOS', counter)
            counter = self.process(file, 'Serviços', '_', ',', 1, 'NOTAS FISCAIS', counter)

        print(f"\n\033[32m{counter}\033[0m Foram encontrados na base atual de clientes.")