from __future__ import annotations

import pandas as pd


class ClienteValidationError(ValueError):
    """Erro crítico de integridade na dimensão de clientes."""


def validar_clientes(
    clientes: pd.DataFrame,
) -> list[str]:
    """
    Valida integridade dos clientes.

    Regras:
    - CodigoCliente duplicado -> erro crítico.
    - CnpjCPF duplicado -> alerta.
    - CNPJ/CPF vazio não entra na validação de duplicidade.
    """

    alertas: list[str] = []

    # ============================================================
    # 1. CodigoCliente
    # ============================================================

    codigo_valido = (
        clientes["CodigoCliente"].notna()
        & clientes["CodigoCliente"].ne("")
    )

    codigos_duplicados = clientes.loc[
        codigo_valido
        & clientes["CodigoCliente"].duplicated(keep=False),
        [
            "CodigoCliente",
            "CnpjCPF",
            "NomeFantasia",
            "RazaoSocial",
        ],
    ].copy()

    if not codigos_duplicados.empty:

        codigos = (
            codigos_duplicados["CodigoCliente"]
            .dropna()
            .unique()
            .tolist()
        )

        raise ClienteValidationError(
            "Foram encontrados CodigoCliente duplicados: "
            + ", ".join(map(str, codigos))
        )

    # ============================================================
    # 2. CNPJ / CPF
    # ============================================================

    cnpj_valido = (
        clientes["CnpjCPF"].notna()
        & clientes["CnpjCPF"].ne("")
    )

    cnpjs_duplicados = clientes.loc[
        cnpj_valido
        & clientes["CnpjCPF"].duplicated(keep=False),
        [
            "CnpjCPF",
            "CodigoCliente",
            "NomeFantasia",
            "RazaoSocial",
        ],
    ].copy()

    if not cnpjs_duplicados.empty:

        cnpjs = (
            cnpjs_duplicados["CnpjCPF"]
            .dropna()
            .unique()
            .tolist()
        )

        alertas.append(
            "Foram encontrados CNPJ/CPF duplicados: "
            + ", ".join(map(str, cnpjs))
        )

    return alertas