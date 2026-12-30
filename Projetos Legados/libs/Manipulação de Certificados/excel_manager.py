import pandas as pd

class Process_Excel:
    def __init__(self, file=None, sheet_name=None, value=None, column=None):
        self.file = file
        self.sheet_name = sheet_name
        self.value = value
        self.column = column
    
    def read_file(self, file, sheet_name):
        if file is not None and sheet_name is not None:
            try:
                df = pd.read_excel(file, sheet_name=sheet_name)
                return df
            except Exception as e:
                print(f'[{type(e)}] Erro na leitura do arquivo Excel {file}:\n{e}')
                return None
        else:
            return None
        
    def loc_value(self, df, value, column=None, recoil=None):
        if df is not None and value is not None:
            try:
                if column is not None:
                    rows = df[df[column].astype(str).str.contains(value, na=False, case=False)].index[0]
                    if isinstance(rows, int) and recoil is not None:
                        rows = rows+recoil
                        return rows
                    else:
                        return rows
                else:
                    mask = df.apply(lambda row: row.astype(str).str.contains(value, na=False, case=False).any(), axis=1)
                    rows = df[mask].index[0]
                    if isinstance(rows, int) and recoil is not None:
                        rows = rows + recoil
                        return rows
                    else:
                        return rows
            except IndexError:
                print(f"Valor '{value}' não encontrado no DataFrame")
                return None
            except Exception as e:
                print(f"[{type(e)}] Erro na busca do item ({value}) no Dataframe.\n{e}")
                return None
        else:
            print("DataFrame ou valor de busca não fornecidos")
            return None