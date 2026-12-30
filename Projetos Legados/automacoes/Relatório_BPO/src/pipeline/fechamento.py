from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Callable

import pandas as pd

from src.omie.client import OmieClient

from src.raw.clientes import carregar_clientes
from src.raw.categorias import carregar_categorias
from src.raw.contas_correntes import carregar_contas_correntes
from src.raw.recebimentos import carregar_recebimentos
from src.raw.pagamentos import carregar_pagamentos
from src.raw.faturamento import carregar_faturamento
from src.raw.mapa_plano_contas import carregar_mapa_plano_contas

from src.staging.clientes import transformar_clientes
from src.staging.categorias import transformar_categorias
from src.staging.contas_correntes import transformar_contas_correntes
from src.staging.movimentos import expandir_movimentos

from src.staging.recebimentos import (
    preparar_recebimentos,
    filtrar_recebimentos,
)

from src.staging.pagamentos import (
    preparar_pagamentos,
    filtrar_pagamentos,
)

from src.staging.faturamento import transformar_faturamento
from src.staging.boletos import criar_boletos

from src.staging.mapa_plano_contas import (
    transformar_mapa_plano_contas,
)

from src.validation.clientes import validar_clientes
from src.validation.mapa_plano_contas import validar_mapa_plano_contas

from src.model.movimentos import (
    criar_fato_movimentos,
    enriquecer_fato_movimentos,
    criar_fonte_recebto_pgto,
)

from src.model.pagamentos_detalhados import (
    criar_pagamentos_detalhados,
)


@dataclass
class ResultadoFechamento:
    """
    Todas as bases produzidas por um fechamento mensal.
    """
    clientes: pd.DataFrame
    categorias: pd.DataFrame
    contas_correntes: pd.DataFrame
    mapa_plano_contas: pd.DataFrame

    # Bases intermediárias
    stg_recebimentos_base: pd.DataFrame
    recebimentos_preparados: pd.DataFrame

    stg_pagamentos_base: pd.DataFrame
    pagamentos_preparados: pd.DataFrame

    # Bases finais
    recebimentos: pd.DataFrame
    pagamentos: pd.DataFrame
    movimentos: pd.DataFrame

    recebto_pgto: pd.DataFrame
    pagamentos_detalhados: pd.DataFrame

    faturamento: pd.DataFrame
    boletos: pd.DataFrame

    estatisticas_recebimentos: dict[str, int]
    estatisticas_pagamentos: dict[str, int]

    contagens_raw: dict[str, int]
    alertas_clientes: list[str]


CallbackProgresso = Callable[[str, dict[str, Any]], None]


def _notificar(
    callback: CallbackProgresso | None,
    etapa: str,
    **dados: Any,
) -> None:
    if callback is not None:
        callback(etapa, dados)


def executar_fechamento(
    data_inicial: date,
    data_final: date,
    caminho_v1: str | Path,
    client: OmieClient | None = None,
    callback_progresso: CallbackProgresso | None = None,
) -> ResultadoFechamento:
    """
    Executa todo o pipeline financeiro do período.

    As chamadas à Omie são reutilizadas sempre que possível.

    Movimentos R:
        Recebimentos
        Boletos

    Movimentos P:
        Pagamentos
        Pagtos Detalhados

    Movimentos R por emissão:
        Faturamento
    """

    if data_final < data_inicial:
        raise ValueError(
            "data_final não pode ser menor "
            "que data_inicial."
        )

    if client is None:
        client = OmieClient()

    caminho_v1 = Path(caminho_v1)
    _notificar(callback_progresso, "inicio")


    # ========================================================
    # CLIENTES
    # ========================================================

    _notificar(callback_progresso, "consultando_clientes")
    raw_clientes = carregar_clientes(
        client
    )

    stg_clientes = transformar_clientes(
        raw_clientes
    )

    alertas_clientes = validar_clientes(
        stg_clientes
    )
    _notificar(callback_progresso, "clientes", quantidade=len(stg_clientes), dataframe=stg_clientes)


    # ========================================================
    # CATEGORIAS
    # ========================================================

    _notificar(callback_progresso, "consultando_categorias")
    raw_categorias = carregar_categorias(
        client
    )

    stg_categorias = transformar_categorias(
        raw_categorias
    )
    _notificar(callback_progresso, "categorias", quantidade=len(stg_categorias), dataframe=stg_categorias)


    # ========================================================
    # CONTAS CORRENTES
    # ========================================================

    _notificar(callback_progresso, "consultando_contas_correntes")
    raw_contas_correntes = carregar_contas_correntes(
        client
    )

    stg_contas_correntes = transformar_contas_correntes(
        raw_contas_correntes
    )
    _notificar(
        callback_progresso,
        "contas_correntes",
        quantidade=len(stg_contas_correntes),
        dataframe=stg_contas_correntes,
    )


    # ========================================================
    # MAPA PLANO DE CONTAS
    # ========================================================

    _notificar(callback_progresso, "carregando_plano_contas")
    raw_mapa_plano_contas = carregar_mapa_plano_contas(
        str(caminho_v1)
    )

    stg_mapa_plano_contas = (
        transformar_mapa_plano_contas(
            raw_mapa_plano_contas
        )
    )

    validar_mapa_plano_contas(
        stg_mapa_plano_contas
    )


    # ========================================================
    # RECEBIMENTOS
    #
    # UMA chamada à API que será reutilizada por:
    # - Recebimentos
    # - Boletos
    # ========================================================

    _notificar(callback_progresso, "consultando_recebimentos")
    raw_recebimentos = carregar_recebimentos(
        client=client,
        data_inicial=data_inicial,
        data_final=data_final,
    )

    stg_recebimentos_base = expandir_movimentos(
        raw_recebimentos
    )

    recebimentos_preparados = preparar_recebimentos(
        stg_recebimentos_base
    )

    fato_recebimentos, stats_recebimentos = (
        filtrar_recebimentos(
            recebimentos_preparados
        )
    )
    _notificar(
        callback_progresso,
        "recebimentos",
        quantidade=len(fato_recebimentos),
        dataframe=fato_recebimentos,
    )


    # ========================================================
    # BOLETOS
    #
    # Reutiliza recebimentos_preparados.
    # NÃO chama a Omie novamente.
    # ========================================================

    boletos = criar_boletos(
        recebimentos_preparados=recebimentos_preparados,
        clientes=stg_clientes,
    )
    _notificar(callback_progresso, "boletos", quantidade=len(boletos), dataframe=boletos)


    # ========================================================
    # PAGAMENTOS
    # ========================================================

    _notificar(callback_progresso, "consultando_pagamentos")
    raw_pagamentos = carregar_pagamentos(
        client=client,
        data_inicial=data_inicial,
        data_final=data_final,
    )

    stg_pagamentos_base = expandir_movimentos(
        raw_pagamentos
    )

    pagamentos_preparados = preparar_pagamentos(
        stg_pagamentos_base
    )

    fato_pagamentos, stats_pagamentos = (
        filtrar_pagamentos(
            pagamentos_preparados
        )
    )
    _notificar(
        callback_progresso,
        "pagamentos",
        quantidade=len(fato_pagamentos),
        dataframe=fato_pagamentos,
    )


    # ========================================================
    # PAGAMENTOS DETALHADOS
    #
    # Não chama API.
    # ========================================================

    _notificar(callback_progresso, "montando_pagamentos_detalhados")
    pagamentos_detalhados = (
        criar_pagamentos_detalhados(
            fato_pagamentos=fato_pagamentos,
            mapa_plano_contas=stg_mapa_plano_contas,
            clientes=stg_clientes,
        )
    )


    # ========================================================
    # FATO MOVIMENTOS
    # ========================================================

    fato_movimentos = criar_fato_movimentos(
        fato_recebimentos=fato_recebimentos,
        fato_pagamentos=fato_pagamentos,
    )

    fato_movimentos = enriquecer_fato_movimentos(
        fato_movimentos=fato_movimentos,
        contas_correntes=stg_contas_correntes,
    )
    _notificar(
        callback_progresso,
        "movimentos",
        quantidade=len(fato_movimentos),
        saldo=float(fato_movimentos["Valor"].sum()),
        dataframe=fato_movimentos,
    )


    # ========================================================
    # VALIDAÇÃO DE CONTAS CORRENTES
    # ========================================================

    sem_conta = fato_movimentos[
        "ContasCorrente.descricao"
    ].isna()

    if sem_conta.any():

        codigos = (
            fato_movimentos.loc[
                sem_conta,
                "nCodCC",
            ]
            .dropna()
            .unique()
            .tolist()
        )

        raise ValueError(
            "Existem movimentos sem correspondência "
            "em Contas Correntes. "
            f"nCodCC: {codigos}"
        )


    # ========================================================
    # RECEBTO E PGTO
    # ========================================================

    recebto_pgto = criar_fonte_recebto_pgto(
        fato_movimentos
    )


    # ========================================================
    # FATURAMENTO
    #
    # Necessita chamada separada porque a API é consultada
    # por data de EMISSÃO, não por data de pagamento.
    # ========================================================

    _notificar(callback_progresso, "consultando_faturamento")
    raw_faturamento = carregar_faturamento(
        client=client,
        data_inicial=data_inicial,
        data_final=data_final,
    )

    faturamento = transformar_faturamento(
        raw_faturamento=raw_faturamento,
        clientes=stg_clientes,
    )
    _notificar(
        callback_progresso,
        "faturamento",
        quantidade=len(faturamento),
        dataframe=faturamento,
    )


    # ========================================================
    # VALIDAÇÕES FINANCEIRAS
    # ========================================================

    quantidade_esperada = (
        len(fato_recebimentos)
        + len(fato_pagamentos)
    )

    if len(fato_movimentos) != quantidade_esperada:

        raise ValueError(
            "Quantidade inconsistente em Movimentos."
        )


    total_esperado = round(
        fato_recebimentos["Valor"].sum()
        + fato_pagamentos["Valor"].sum(),
        2,
    )

    total_movimentos = round(
        fato_movimentos["Valor"].sum(),
        2,
    )

    if total_movimentos != total_esperado:

        raise ValueError(
            "Total financeiro inconsistente em "
            "Fato Movimentos. "
            f"Esperado: {total_esperado:.2f}. "
            f"Obtido: {total_movimentos:.2f}."
        )


    if (
        fato_pagamentos["Valor"] > 0
    ).any():

        raise ValueError(
            "Existem pagamentos com Valor positivo."
        )


    # ========================================================
    # RESULTADO
    # ========================================================

    return ResultadoFechamento(
        clientes=stg_clientes,
        categorias=stg_categorias,
        contas_correntes=stg_contas_correntes,
        mapa_plano_contas=stg_mapa_plano_contas,

        recebimentos=fato_recebimentos,
        pagamentos=fato_pagamentos,
        movimentos=fato_movimentos,
        stg_recebimentos_base=stg_recebimentos_base,
        recebimentos_preparados=recebimentos_preparados,

        stg_pagamentos_base=stg_pagamentos_base,
        pagamentos_preparados=pagamentos_preparados,

        recebto_pgto=recebto_pgto,
        pagamentos_detalhados=pagamentos_detalhados,

        faturamento=faturamento,
        boletos=boletos,

        estatisticas_recebimentos=stats_recebimentos,
        estatisticas_pagamentos=stats_pagamentos,

        contagens_raw={
            "clientes": len(raw_clientes),
            "categorias": len(raw_categorias),
            "contas_correntes": len(
                raw_contas_correntes
            ),
            "recebimentos": len(
                raw_recebimentos
            ),
            "pagamentos": len(
                raw_pagamentos
            ),
            "faturamento": len(
                raw_faturamento
            ),
        },

        alertas_clientes=alertas_clientes,
    )
