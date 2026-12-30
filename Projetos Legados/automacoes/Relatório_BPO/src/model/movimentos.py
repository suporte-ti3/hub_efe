from __future__ import annotations

import pandas as pd


def criar_fato_movimentos(
    fato_recebimentos: pd.DataFrame,
    fato_pagamentos: pd.DataFrame,
) -> pd.DataFrame:
    """
    Une Recebimentos e Pagamentos em um único fato financeiro.

    Valida que nenhuma linha foi perdida durante a união.
    """

    recebimentos = fato_recebimentos.copy()
    pagamentos = fato_pagamentos.copy()

    fato_movimentos = pd.concat(
        [
            recebimentos,
            pagamentos,
        ],
        ignore_index=True,
    )

    quantidade_esperada = (
        len(recebimentos)
        + len(pagamentos)
    )

    if len(fato_movimentos) != quantidade_esperada:
        raise ValueError(
            "Quantidade inconsistente em fatoMovimentos. "
            f"Esperado: {quantidade_esperada}. "
            f"Obtido: {len(fato_movimentos)}."
        )

    return fato_movimentos

def enriquecer_fato_movimentos(
    fato_movimentos: pd.DataFrame,
    contas_correntes: pd.DataFrame,
) -> pd.DataFrame:
    """
    Adiciona a descrição da conta corrente ao fato de movimentos.

    O join deve preservar exatamente a quantidade de movimentos.
    """

    df = fato_movimentos.copy()

    contas = contas_correntes[
        [
            "nCodCC",
            "descricao",
        ]
    ].copy()

    contas = contas.rename(
        columns={
            "descricao": "ContasCorrente.descricao",
        }
    )

    quantidade_antes = len(df)

    df = df.merge(
        contas,
        how="left",
        on="nCodCC",
        validate="many_to_one",
    )

    quantidade_depois = len(df)

    if quantidade_antes != quantidade_depois:
        raise ValueError(
            "O join com Contas Correntes alterou "
            "a quantidade de movimentos."
        )

    # Nome utilizado no relatório/tabela dinâmica da V1
    df["cNatureza"] = df["cNatureza"].replace(
        {
            "R": "1. Recebimento",
            "P": "2. Pagamento",
        }
    )

    return df

def criar_fonte_recebto_pgto(
    fato_movimentos: pd.DataFrame,
) -> pd.DataFrame:
    """
    Cria a fonte utilizada pelo relatório/pivot
    'Recebto e Pgto' da V1.
    """

    colunas = [
        "cNatureza",
        "ContasCorrente.descricao",
        "Valor",
    ]

    return (
        fato_movimentos[
            colunas
        ]
        .copy()
        .reset_index(drop=True)
    )