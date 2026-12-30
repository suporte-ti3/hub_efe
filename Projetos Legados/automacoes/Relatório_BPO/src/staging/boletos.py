from __future__ import annotations

import pandas as pd

from src.staging.documentos import (
    normalizar_documento,
    substituir_texto_vazio_por_na,
)


CATEGORIA_BOLETOS = "1.01.98"


def _completar_cliente_por_titulo(df: pd.DataFrame) -> pd.DataFrame:
    """Propaga cliente/documento da linha do título para sua baixa bancária."""
    resultado = df.copy()

    for coluna in ["nCodCliente", "cCPFCNPJCliente"]:
        if coluna not in resultado.columns:
            resultado[coluna] = pd.Series(
                pd.NA,
                index=resultado.index,
                dtype="string",
            )
        else:
            resultado[coluna] = substituir_texto_vazio_por_na(
                resultado[coluna]
            )

    if "nCodTitulo" not in resultado.columns:
        return resultado

    referencias = resultado.loc[
        resultado["nCodTitulo"].notna()
        & (
            resultado["nCodCliente"].notna()
            | resultado["cCPFCNPJCliente"].notna()
        ),
        ["nCodTitulo", "nCodCliente", "cCPFCNPJCliente"],
    ].copy()

    for coluna in ["nCodCliente", "cCPFCNPJCliente"]:
        conflitos = (
            referencias.dropna(subset=[coluna])
            .groupby("nCodTitulo")[coluna]
            .nunique()
        )
        titulos_conflitantes = conflitos.loc[conflitos.gt(1)].index.tolist()
        if titulos_conflitantes:
            raise ValueError(
                f"Boletos com {coluna} conflitante para nCodTitulo: "
                + ", ".join(map(str, titulos_conflitantes[:10]))
            )

        mapa = (
            referencias.dropna(subset=[coluna])
            .drop_duplicates(subset=["nCodTitulo"], keep="first")
            .set_index("nCodTitulo")[coluna]
        )
        resultado[coluna] = resultado[coluna].fillna(
            resultado["nCodTitulo"].map(mapa)
        )

    return resultado


def criar_boletos(
    recebimentos_preparados: pd.DataFrame,
    clientes: pd.DataFrame,
) -> pd.DataFrame:
    """
    Reproduz a consulta Boletos da V1.

    Importante:
    - parte da base de recebimentos ANTES dos filtros finais
      específicos de Recebimentos;
    - filtra pela categoria PRINCIPAL 1.01.98;
    - utiliza nValPago, e não a coluna Valor calculada.
    """

    df = _completar_cliente_por_titulo(recebimentos_preparados)


    # ========================================================
    # MESMOS FILTROS INICIAIS DA V1
    # ========================================================

    df = df.loc[
        df["cOrigem"].fillna("") != "TRAR"
    ].copy()

    df = df.loc[
        df["cStatus"].fillna("") != "CANCELADO"
    ].copy()

    df = df.loc[
        df["cLiquidado"].fillna("") != "S"
    ].copy()


    # ========================================================
    # CATEGORIA PRINCIPAL DO BOLETO
    #
    # Atenção:
    # a V1 usa cCodCategPrincipal e NÃO cCodCateg efetiva.
    # ========================================================

    df = df.loc[
        df["cCodCategPrincipal"]
        == CATEGORIA_BOLETOS
    ].copy()


    # ========================================================
    # CLIENTES
    # ========================================================

    clientes_join = clientes[
        [
            "CodigoCliente",
            "CnpjCPF",
            "RazaoSocial",
        ]
    ].copy()

    clientes_join["CodigoCliente"] = (
        clientes_join["CodigoCliente"]
        .astype("string")
        .str.strip()
    )

    clientes_join["DocumentoNormalizado"] = normalizar_documento(
        clientes_join["CnpjCPF"]
    )

    if "cCPFCNPJCliente" in df.columns:
        df["DocumentoOriginal"] = substituir_texto_vazio_por_na(
            df["cCPFCNPJCliente"]
        )
    else:
        df["DocumentoOriginal"] = pd.Series(
            pd.NA,
            index=df.index,
            dtype="string",
        )

    df["DocumentoNormalizado"] = normalizar_documento(
        df["DocumentoOriginal"]
    )

    quantidade_antes = len(df)

    df = df.merge(
        clientes_join[["CodigoCliente", "CnpjCPF", "RazaoSocial"]].rename(
            columns={
                "CnpjCPF": "CnpjCPFPorCodigo",
                "RazaoSocial": "RazaoSocialPorCodigo",
            }
        ),
        how="left",
        left_on="nCodCliente",
        right_on="CodigoCliente",
        validate="many_to_one",
    )

    if len(df) != quantidade_antes:
        raise ValueError(
            "O join de Boletos com Clientes alterou "
            "a quantidade de registros."
        )

    clientes_por_documento = (
        clientes_join.loc[
            clientes_join["DocumentoNormalizado"].notna(),
            ["DocumentoNormalizado", "CnpjCPF", "RazaoSocial"],
        ]
        .drop_duplicates(subset=["DocumentoNormalizado"], keep="first")
        .rename(
            columns={
                "CnpjCPF": "CnpjCPFPorDocumento",
                "RazaoSocial": "RazaoSocialPorDocumento",
            }
        )
    )

    df = df.merge(
        clientes_por_documento,
        how="left",
        on="DocumentoNormalizado",
        validate="many_to_one",
    )

    if len(df) != quantidade_antes:
        raise ValueError(
            "O fallback de Boletos por CNPJ/CPF alterou "
            "a quantidade de registros."
        )

    df["CnpjCPF"] = substituir_texto_vazio_por_na(
        df["CnpjCPFPorCodigo"]
    ).fillna(
        substituir_texto_vazio_por_na(df["CnpjCPFPorDocumento"])
    ).fillna(df["DocumentoOriginal"])

    df["RazaoSocial"] = substituir_texto_vazio_por_na(
        df["RazaoSocialPorCodigo"]
    ).fillna(
        substituir_texto_vazio_por_na(df["RazaoSocialPorDocumento"])
    )


    # ========================================================
    # COLUNAS DA V1
    # ========================================================

    df = df[
        [
            "CnpjCPF",
            "RazaoSocial",
            "dDtPagamento",
            "nValPago",
        ]
    ].copy()


    # ========================================================
    # ORDENAÇÃO
    # ========================================================

    df = df.sort_values(
        "dDtPagamento",
        na_position="last",
    )


    # ========================================================
    # NOMES EXATOS DA V1
    # ========================================================

    df = df.rename(
        columns={
            "CnpjCPF": "CNPJ/CPF",
            "RazaoSocial": "Razão Social",
            "dDtPagamento": "Data de Pagamento",
            "nValPago": "Valor (R$)",
        }
    )

    return df.reset_index(drop=True)
