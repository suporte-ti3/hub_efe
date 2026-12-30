import re
import unicodedata
from dataclasses import dataclass
from typing import Callable, Iterable, Any

from rapidfuzz import fuzz, process


PALAVRAS_IRRELEVANTES_PADRAO = {
    'LTDA', 'ME', 'EIRELI', 'S', 'A', 'SA', 'EPP', 'EMPRESA', 'GRUPO', 'HOLDING',
    'INDUSTRIA', 'COMERCIO', 'SERVICOS', 'CONSORTE', 'CONSORCIO',
    'DE', 'DA', 'DO', 'DAS', 'DOS', 'INOVACAO'
}


@dataclass
class ItemNormalizado:
    original: Any
    normalizado: str


@dataclass
class ResultadoMatch:
    status: str
    consulta_original: str
    consulta_normalizada: str
    melhor_original: str
    melhor_normalizado: str
    score: float | str
    descricao: str


def valor_vazio(valor) -> bool:
    if valor is None:
        return True
    texto = str(valor).strip()
    return texto == '' or texto.lower() == 'nan'


def normalizar_espacos(texto: str) -> str:
    return re.sub(r'\s+', ' ', str(texto)).strip()


def remover_acentos(texto: str) -> str:
    texto = unicodedata.normalize('NFKD', str(texto))
    return ''.join(c for c in texto if not unicodedata.combining(c))


def normalizar_nome(texto: str, palavras_irrelevantes=None) -> str:
    if valor_vazio(texto):
        return ''

    palavras_irrelevantes = palavras_irrelevantes or PALAVRAS_IRRELEVANTES_PADRAO
    texto = remover_acentos(str(texto).strip().upper())
    texto = re.sub(r'[^A-Z0-9]', ' ', texto)
    return ' '.join(parte for parte in texto.split() if parte not in palavras_irrelevantes)


def preparar_itens(
    itens: Iterable,
    normalizador: Callable[[str], str] = normalizar_nome
) -> list[ItemNormalizado]:
    saida = []
    for item in itens:
        item_norm = normalizador(item)
        if item_norm:
            saida.append(ItemNormalizado(original=item, normalizado=item_norm))
    return saida


def match_por_inclusao(
    consulta_original: str,
    consulta_normalizada: str,
    itens_preparados: list[ItemNormalizado],
    inverso: bool = False
) -> ResultadoMatch | None:
    descricao = (
        'MATCH PARCIAL (item dentro da consulta)'
        if inverso else
        'MATCH PARCIAL (consulta dentro do item)'
    )

    for item in itens_preparados:
        condicao = (
            item.normalizado in consulta_normalizada
            if inverso else
            consulta_normalizada in item.normalizado
        )
        if condicao:
            return ResultadoMatch(
                status='encontrado',
                consulta_original=consulta_original,
                consulta_normalizada=consulta_normalizada,
                melhor_original=str(item.original),
                melhor_normalizado=item.normalizado,
                score=100,
                descricao=descricao,
            )
    return None


def match_por_similaridade(
    consulta_original: str,
    consulta_normalizada: str,
    itens_preparados: list[ItemNormalizado],
    limite_match_automatico: int = 90,
    limite_revisao_manual: int = 80,
    scorer=fuzz.token_set_ratio,
) -> ResultadoMatch:
    if not itens_preparados:
        return ResultadoMatch(
            status='nao_encontrado',
            consulta_original=consulta_original,
            consulta_normalizada=consulta_normalizada,
            melhor_original='',
            melhor_normalizado='',
            score='',
            descricao='Nenhum item disponível para comparação',
        )

    lista_normalizada = [item.normalizado for item in itens_preparados]
    melhor = process.extractOne(consulta_normalizada, lista_normalizada, scorer=scorer)

    if not melhor:
        return ResultadoMatch(
            status='nao_encontrado',
            consulta_original=consulta_original,
            consulta_normalizada=consulta_normalizada,
            melhor_original='',
            melhor_normalizado='',
            score='',
            descricao='Nenhum resultado de similaridade',
        )

    _, score, indice = melhor
    item = itens_preparados[indice]

    if score >= limite_match_automatico:
        status = 'encontrado'
        descricao = 'SIMILARIDADE AUTOMÁTICA'
    elif score >= limite_revisao_manual:
        status = 'revisar'
        descricao = 'REVISAR MANUALMENTE'
    else:
        status = 'nao_encontrado'
        descricao = f'Similaridade abaixo do limite ({score})'

    return ResultadoMatch(
        status=status,
        consulta_original=consulta_original,
        consulta_normalizada=consulta_normalizada,
        melhor_original=str(item.original),
        melhor_normalizado=item.normalizado,
        score=score,
        descricao=descricao,
    )


def encontrar_melhor_match(
    consulta: str,
    itens_preparados: list[ItemNormalizado],
    normalizador: Callable[[str], str] = normalizar_nome,
    limite_match_automatico: int = 90,
    limite_revisao_manual: int = 80,
    scorer=fuzz.token_set_ratio,
) -> ResultadoMatch:
    consulta_norm = normalizador(consulta)

    if not consulta_norm:
        return ResultadoMatch(
            status='nao_encontrado',
            consulta_original=consulta,
            consulta_normalizada='',
            melhor_original='',
            melhor_normalizado='',
            score='',
            descricao='Nome vazio ou inválido',
        )

    resultado = match_por_inclusao(consulta, consulta_norm, itens_preparados, inverso=False)
    if resultado:
        return resultado

    resultado = match_por_inclusao(consulta, consulta_norm, itens_preparados, inverso=True)
    if resultado:
        return resultado

    return match_por_similaridade(
        consulta_original=consulta,
        consulta_normalizada=consulta_norm,
        itens_preparados=itens_preparados,
        limite_match_automatico=limite_match_automatico,
        limite_revisao_manual=limite_revisao_manual,
        scorer=scorer,
    )