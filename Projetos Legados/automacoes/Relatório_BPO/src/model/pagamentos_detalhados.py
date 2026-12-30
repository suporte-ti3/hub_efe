from __future__ import annotations

import pandas as pd


CATEGORIAS_COM_COLABORADOR = {
    "2.03.01",  # Salários
    "2.10.98",  # Antecipação de Distribuição de Lucros
}


def criar_pagamentos_detalhados(
    fato_pagamentos: pd.DataFrame,
    mapa_plano_contas: pd.DataFrame,
    clientes: pd.DataFrame,
) -> pd.DataFrame:
    """
    Enriquece os pagamentos finais com o mapa
    do plano de contas da V1 e identifica colaboradores/sócios
    nas categorias que exigem detalhamento nominal.
    """

    pagamentos = fato_pagamentos.copy()

    mapa = mapa_plano_contas[
        [
            "codigoCategoriaOmie",
            "codigoPC",
            "DescriçãoOmie",
            "descriçãoPC",
        ]
    ].copy()

    quantidade_antes = len(pagamentos)
    total_antes = pagamentos["Valor"].sum()

    pagamentos = pagamentos.merge(
        mapa,
        how="left",
        left_on="cCodCategEfetiva",
        right_on="codigoCategoriaOmie",
        validate="many_to_one",
    )

    sem_mapeamento = pagamentos["DescriçãoOmie"].isna()
    if sem_mapeamento.any():
        categorias = (
            pagamentos.loc[sem_mapeamento, "cCodCategEfetiva"]
            .fillna("<vazio>")
            .astype("string")
            .unique()
            .tolist()
        )
        raise ValueError(
            "Existem pagamentos com categoria sem correspondência "
            "em mapaPlanoContas. "
            f"Códigos: {categorias}"
        )

    pagamentos["descriçãoPC"] = (
        pagamentos["descriçãoPC"]
        .astype("string")
        .str.replace(r"^\d+\.\s*", "", regex=True)
    )

    quantidade_depois = len(pagamentos)
    total_depois = pagamentos["Valor"].sum()

    if quantidade_antes != quantidade_depois:
        raise ValueError(
            "O join com mapaPlanoContas alterou "
            "a quantidade de pagamentos."
        )

    if round(total_antes, 2) != round(total_depois, 2):
        raise ValueError(
            "O join com mapaPlanoContas alterou "
            "o total financeiro dos pagamentos."
        )

    clientes_join = clientes[
        [
            "CodigoCliente",
            "NomeFantasia",
            "RazaoSocial",
        ]
    ].copy()

    for coluna in ["CodigoCliente", "NomeFantasia", "RazaoSocial"]:
        clientes_join[coluna] = (
            clientes_join[coluna]
            .astype("string")
            .str.strip()
        )

    pagamentos = pagamentos.merge(
        clientes_join,
        how="left",
        left_on="nCodCliente",
        right_on="CodigoCliente",
        validate="many_to_one",
    )

    nome_fantasia = pagamentos["NomeFantasia"].replace("", pd.NA)
    razao_social = pagamentos["RazaoSocial"].replace("", pd.NA)
    nome_cliente = nome_fantasia.fillna(razao_social)

    detalhar = pagamentos["cCodCategEfetiva"].isin(
        CATEGORIAS_COM_COLABORADOR
    )
    pagamentos["Colaborador"] = nome_cliente.where(detalhar, pd.NA)

    sem_colaborador = detalhar & pagamentos["Colaborador"].isna()
    if sem_colaborador.any():
        titulos = pagamentos.loc[
            sem_colaborador,
            ["nCodTitulo", "nCodCliente", "cCodCategEfetiva"],
        ].to_dict("records")
        raise ValueError(
            "Existem pagamentos de Salários ou Antecipação de "
            "Distribuição de Lucros sem colaborador/sócio identificado "
            "no cadastro de clientes e fornecedores da Omie. "
            f"Lançamentos: {titulos}"
        )

    return pagamentos
