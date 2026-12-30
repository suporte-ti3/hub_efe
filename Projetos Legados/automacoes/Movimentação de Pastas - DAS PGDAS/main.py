import pandas as pd
import config
import functions
import os

base_path = input("Digíte o caminho dos arquivos DAS:\n")
competencia = input("Digite a competência de busca dos arquivos [mm/aaaa]:\n").replace("/", "").replace(" ", "")
mes = competencia[0:2]
ano = competencia[2:6]
df = config.df
df = pd.read_excel(df, sheet_name="Ativos")
client_base = r'Z:\Comum\Clientes'

counter = 0
files = os.listdir(base_path)
files = [f for f in files if not (f.startswith('Relatorio') or f.startswith('Relatório'))]

print(f"Total de arquivos encontrados: {(len(files))}")

for file in files:
    if file.startswith("DAS - API Integra Contador - Empresa"):
        code = int(functions.separate(file, caractere=" ", separator=",", position=7))
        result = functions.locate(search_value=code, column_base='Código da Domínio', column_name='Pasta', df=df)
        path = functions.make_path(client_base, result, 'GUIAS IMPOSTOS REQUERIMENTOS', ano, mes)
        if path is not None:
            f = fr'{base_path}\{file}'
            counter = functions.move_files(path, f, counter)

    elif file.startswith("Declaração Mensal_Recibo DAS - API Integra Contador - Empresa") and file.endswith(f'{competencia}.pdf'):
        code = int(functions.separate(file, caractere=" ", separator=",", position=9))
        result = functions.locate(search_value=code, column_base='Código da Domínio', column_name='Pasta', df=df)
        path = functions.make_path(client_base, result, 'GUIAS IMPOSTOS REQUERIMENTOS', ano, mes)
        if path is not None:
            f = fr'{base_path}\{file}'
            counter = functions.move_files(path, f, counter)

    elif file.startswith("Anexo") and file.endswith(f"{competencia}.pdf"):
        code = int(functions.separate(file, caractere='_', separator=",", position=1))
        result = functions.locate(search_value=code, column_base="Código da Domínio", column_name="Pasta", df=df)
        path = functions.make_path(client_base, result, 'GUIAS IMPOSTOS REQUERIMENTOS', ano, mes)
        if path is not None:
            f = fr'{base_path}\{file}'
            counter = functions.move_files(path, f, counter)

    elif file.startswith("Memória de cálculo") and file.endswith(f"{competencia}.pdf"):
        code = int(functions.separate(file, caractere='_', separator=",", position=1))
        result = functions.locate(search_value=code, column_base="Código da Domínio", column_name="Pasta", df=df)
        path = functions.make_path(client_base, result, 'GUIAS IMPOSTOS REQUERIMENTOS', ano, mes)
        if path is not None:
            f = fr'{base_path}\{file}'
            counter = functions.move_files(path, f, counter)

    elif file.startswith("Simples Nacional") and file.endswith(f"{competencia}.pdf"):
        code = int(functions.separate(file, caractere='_', separator=",", position=1))
        result = functions.locate(search_value=code, column_base="Código da Domínio", column_name="Pasta", df=df)
        path = functions.make_path(client_base, result, 'GUIAS IMPOSTOS REQUERIMENTOS', ano, mes)
        if path is not None:
            f = fr'{base_path}\{file}'
            counter = functions.move_files(path, f, counter)

    elif file.startswith("NFS-e Arquivo XML - ABRASF") and file.endswith(".pdf"):
        code = int(functions.separate(file, caractere=' ', separator=",", position=6))
        result = functions.locate(search_value=code, column_base="Código da Domínio", column_name="Pasta", df=df)
        path = functions.make_path(client_base, result, 'GUIAS IMPOSTOS REQUERIMENTOS', ano, mes)
        if path is not None:
            f = fr'{base_path}\{file}'
            counter = functions.move_files(path, f, counter)

    elif file.startswith("Serviços") and file.endswith(f"{competencia}.pdf"):
        code = int(functions.separate(file, caractere='_', separator=",", position=1))
        result = functions.locate(search_value=code, column_base="Código da Domínio", column_name="Pasta", df=df)
        path = functions.make_path(client_base, result, 'NOTAS FISCAIS', ano, mes)
        if path is not None:
            f = fr'{base_path}\{file}'
            counter = functions.move_files(path, f, counter)

print(f"\n\033[32m{counter}\033[0m Foram encontrados na base atual de clientes.")