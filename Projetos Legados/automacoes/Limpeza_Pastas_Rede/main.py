import os
import shutil
import pandas as pd

PASTA_CLIENTES = r"Z:\Comum\Clientes"

# Segurança: deixe True primeiro para testar sem alterar nada
MODO_TESTE = False

CAMINHOS_PASTAS_CLIENTES = [
    os.path.join(PASTA_CLIENTES, pasta)
    for pasta in os.listdir(PASTA_CLIENTES)
    if os.path.isdir(os.path.join(PASTA_CLIENTES, pasta))
    and not pasta.startswith("01")
    and not pasta.startswith("02")
    and not pasta.startswith("03")
    and not pasta.startswith("04")
]


class Log:
    def __init__(self, nome_arquivo):
        self.nome_arquivo = nome_arquivo
        self.df = pd.DataFrame(columns=["LOG"])

    def Add(self, mensagem):
        self.df = pd.concat(
            [self.df, pd.DataFrame({"LOG": [mensagem]})],
            ignore_index=True
        )

    def Save(self):
        self.df.to_csv(self.nome_arquivo, index=False, encoding="utf-8-sig")


log = Log("log.csv")

sorted_caminhos = sorted(CAMINHOS_PASTAS_CLIENTES, key=lambda x: os.path.basename(x))

for caminho_cliente in sorted_caminhos:
    nome_cliente = os.path.basename(caminho_cliente)

    caminho_tributario = os.path.join(caminho_cliente, "TRIBUTARIO")

    if not os.path.isdir(caminho_tributario):
        log.Add(f"[IGNORADO] {nome_cliente} - Não tem pasta TRIBUTARIO")
        continue

    caminho_notas_fiscais = os.path.join(caminho_tributario, "NOTAS FISCAIS")

    if not os.path.isdir(caminho_notas_fiscais):
        log.Add(f"[IGNORADO] {nome_cliente} - Não tem pasta NOTAS FISCAIS")
        continue

    caminho_2026 = os.path.join(caminho_notas_fiscais, "2026")

    if not os.path.isdir(caminho_2026):
        log.Add(f"[IGNORADO] {nome_cliente} - Não tem pasta 2026")
        continue

    caminho_5_2026 = os.path.join(caminho_2026, "5.2026")

    if not os.path.isdir(caminho_5_2026):
        log.Add(f"[OK] {nome_cliente} - Não existe pasta incorreta 5.2026")
        continue

    caminho_05_2026 = os.path.join(caminho_2026, "05.2026")

    if not os.path.isdir(caminho_05_2026):
        log.Add(f"[IGNORADO] {nome_cliente} - Existe 5.2026, mas não existe destino 05.2026")
        continue

    try:
        itens = os.listdir(caminho_5_2026)

        if MODO_TESTE:
            for item in itens:
                caminho_origem = os.path.join(caminho_5_2026, item)
                caminho_destino = os.path.join(caminho_05_2026, item)

                if os.path.exists(caminho_destino):
                    log.Add(f"[TESTE] Sobrescreveria: {caminho_destino}")

                log.Add(f"[TESTE] Moveria: {caminho_origem} para {caminho_destino}")

            log.Add(f"[TESTE] Apagaria a pasta se ficasse vazia: {caminho_5_2026}")

        else:
            for item in itens:
                caminho_origem = os.path.join(caminho_5_2026, item)
                caminho_destino = os.path.join(caminho_05_2026, item)

                # Se for pasta, trata como pasta
                if os.path.isdir(caminho_origem):
                    if os.path.exists(caminho_destino):
                        shutil.rmtree(caminho_destino)
                        log.Add(f"[SOBRESCREVENDO PASTA] Removida pasta existente: {caminho_destino}")

                    shutil.move(caminho_origem, caminho_destino)
                    log.Add(f"[MOVIDO] Pasta {caminho_origem} para {caminho_destino}")

                # Se for arquivo, sobrescreve com os.replace()
                else:
                    if os.path.exists(caminho_destino):
                        log.Add(f"[SOBRESCREVENDO ARQUIVO] {caminho_destino}")

                    os.replace(caminho_origem, caminho_destino)
                    log.Add(f"[MOVIDO] Arquivo {caminho_origem} para {caminho_destino}")

            # Só apaga a pasta 5.2026 se realmente ficou vazia
            if not os.listdir(caminho_5_2026):
                os.rmdir(caminho_5_2026)
                log.Add(f"[APAGADO] Pasta vazia removida: {caminho_5_2026}")
            else:
                log.Add(f"[NAO APAGADO] A pasta ainda contém itens: {caminho_5_2026}")

    except Exception as erro:
        log.Add(f"[ERRO] Não foi possível processar {caminho_5_2026}")
        log.Add(f"Motivo: {erro}")

log.Save()