import pandas as pd
import ast
import os

def delete_columns(df, columns: list = None):
    if df is None or columns is None:
        raise Exception("É necessário informar os parâmetros.")
    
    df.drop(columns=columns, inplace=True, errors='ignore')

def extract_names_from_expanded(df: pd.DataFrame) -> pd.DataFrame:
    # Colunas que podem existir
    target_columns = ["clientExpanded", "staffResponsibleExpanded"]
    
    for col in target_columns:
        if col in df.columns:
            # Aplica a extração linha a linha
            df[col] = df[col].apply(lambda x: extract_name_from_dict(x))
    
    return df


def extract_name_from_dict(value):
    if value is None:
        return None
    
    # Se já for um dicionário
    if isinstance(value, dict):
        return value.get("name", value)
    
    # Se for uma string que parece um dicionário
    if isinstance(value, str):
        try:
            # Tenta converter string para dicionário
            dict_obj = ast.literal_eval(value)
            if isinstance(dict_obj, dict):
                return dict_obj.get("name", value)
        except:
            # Se falhar, retorna o valor original
            return value
    
    # Se não for nenhum dos casos acima, retorna o valor original
    return value

def del_local_files(path, prefix_list):
    for file in os.listdir(path):
        if file in prefix_list:
            os.remove(os.path.join(path, file))