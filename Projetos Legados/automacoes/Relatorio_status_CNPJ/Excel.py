from openpyxl import load_workbook

class Excel():

    def __init__(self, path):
        self.path = path

    def open_xlsx(self, path):
        '''
        Abrir um xlsx pelo diretorio e devolver sua instancia

        Retorna uma instancia do excel
        '''
        self.xlsx = load_workbook(path, read_only=True, data_only=True)
        return self.xlsx

    def open_sheet(self, sheet_name, xlsx):
        '''
        usando uma instancia de excel aberta Retorna uma instancia da aba
        '''
        return xlsx[sheet_name]

    def get_list_by_colum(self, colum_name, xlsx, sheet):
        '''
        Pegar os valores de uma coluna, documento e aba especifico e retorna em formato de lista
        '''
        headers = next(sheet.iter_rows(min_row=1, max_row=1, values_only=True))

        try:
            column_index = headers.index(colum_name) + 1
        except ValueError as error:
            raise ValueError(f'Coluna não encontrada: {colum_name}') from error

        return [
            row[0]
            for row in sheet.iter_rows(
                min_row=2,
                min_col=column_index,
                max_col=column_index,
                values_only=True,
            )
            if row[0] is not None
        ]

    def close_xlsx(self):
        '''
        Remove o excel da memoria e fecha qqr instancia.
        '''
        self.xlsx.close()
