import os
import shutil

def separate(text, caractere, separator, position):
    text = text.replace(caractere, separator).split(separator)
    item = str(text[position]).strip()
    return item

def locate(search_value, column_base, column_name, df):
    search = df[df[column_base] == search_value]
    if not search.empty:
        result = search[column_name].iloc[0]
        return result
    else:
        return None

def make_path(base, result, path, year, month):
    if result:
        path = fr'{base}\{result}\TRIBUTARIO\{path}\{year}\{month}.{year}'
        os.makedirs(path, exist_ok=True)
        print(path)
        if os.path.exists(path):
            return path
        else:
            return None

def move_files(path, file, count):
    try:
        shutil.move(file, path)
        print(f'Arquivo: ({file}) movido para:\n{path}\n')
        count += 1
        return count
    except Exception as e:
        print(f'Não foi possível mover o arquivo ({file}) para o diretório ({path})')
        count -= 1
        return count