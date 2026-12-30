from __future__ import annotations

import pandas as pd


COLUNAS_CLIENTES = {
    "cnpj_cpf": "CnpjCPF",
    "codigo_cliente_omie": "CodigoCliente",
    "codigo_cliente_integracao": "CodigoClienteIntegracao",
    "nome_fantasia": "NomeFantasia",
    "razao_social": "RazaoSocial",
}


def transformar_clientes(
    raw_clientes: list[dict],
) -> pd.DataFrame:
    """
    Transforma os clientes RAW da Omie em uma tabela de staging.

    Regras:
    - mantém apenas os campos utilizados pelo relatório;
    - renomeia as colunas para nomes internos padronizados;
    - trata CodigoCliente como texto;
    - preserva CNPJ/CPF como texto;
    - substitui '&amp;' por '&' nos nomes;
    - não remove duplicidades.
    """

    df = pd.DataFrame(raw_clientes)

    colunas_necessarias = list(COLUNAS_CLIENTES.keys())

    colunas_ausentes = [
        coluna
        for coluna in colunas_necessarias
        if coluna not in df.columns
    ]

    if colunas_ausentes:
        raise ValueError(
            "Campos esperados não encontrados nos clientes da Omie: "
            + ", ".join(colunas_ausentes)
        )

    df = df[colunas_necessarias].copy()

    df = df.rename(columns=COLUNAS_CLIENTES)

    df["CodigoCliente"] = (
        df["CodigoCliente"]
        .astype("string")
        .str.strip()
    )

    df["CodigoClienteIntegracao"] = (
        df["CodigoClienteIntegracao"]
        .astype("string")
        .str.strip()
    )

    df["CnpjCPF"] = (
        df["CnpjCPF"]
        .astype("string")
        .str.strip()
    )

    df["NomeFantasia"] = (
        df["NomeFantasia"]
        .astype("string")
        .str.replace("&amp;", "&", regex=False)
        .str.strip()
    )

    df["RazaoSocial"] = (
        df["RazaoSocial"]
        .astype("string")
        .str.replace("&amp;", "&", regex=False)
        .str.strip()
    )

    return df