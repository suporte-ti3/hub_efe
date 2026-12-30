"""Geração do relatório Excel das NFS-e aprovadas pelos filtros.

O arquivo é produzido programaticamente com a mesma estrutura do modelo
``relatorio_exemplo.xlsx`` (aba ``ext`` e colunas A:AU). O modelo contém dados
fiscais reais e, por isso, não é usado nem distribuído em tempo de execução.
"""

from __future__ import annotations

import datetime as dt
import re
import tempfile
import xml.etree.ElementTree as ET
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Iterable

from openpyxl import Workbook
from openpyxl.utils import get_column_letter


CABECALHOS_RELATORIO = (
    "MODALIDADE",
    "COMPETÊNCIA",
    "EMISSÃO",
    "NFS",
    "RPS",
    "SÉRIE",
    "CÓDIGO DE VERIFICAÇÃO",
    "CHAVE ACESSO",
    "NFS-e SUBSTITUÍDA",
    "LOCAL DA PRESTAÇÃO",
    "LOCAL DA INCIDÊNCIA",
    "CNPJ/CPF",
    "INSCRIÇÃO MUNICIPAL",
    "NOME/RAZÃO SOCIAL",
    "CNPJ/CPF",
    "INSCRIÇÃO MUNICIPAL",
    "NOME/RAZÃO SOCIAL",
    "ENDEREÇO",
    "OBRA",
    "SERVIÇO",
    "ATIVIDADE",
    "DESCRIÇÃO",
    "DISCRIMINAÇÃO DO SERVIÇO",
    "VALOR DO SERVIÇO",
    "DESCONTO CONDICIONADO",
    "DESCONTO INCONDICIONADO",
    "DEDUÇÃO/REDUÇÃO",
    "BASE DE CÁLCULO",
    "ALÍQUOTA",
    "ISSQN",
    "IBS",
    "CBS",
    "SITUAÇÃO",
    "RETENÇÃO",
    "EXIGIBILIDADE ISSQN",
    "REGIME ESPECIAL DE TRIBUTAÇÃO",
    "SIMPLES NACIONAL",
    "NBS",
    "INDICADOR DE OPERAÇÃO",
    "CÓDIGO SITUAÇÃO TRIBUTÁRIA",
    "CLASSIFICAÇÃO TRIBUTÁRIA",
    "ESCRITURAÇÃO",
    "MOTIVO DO CANCELAMENTO",
    "DATA/HORA DO CANCELAMENTO",
    "LANÇAMENTO",
    "DAM",
    "DATA E HORA DE INSERÇÃO",
)

# Larguras baseadas no arquivo de referência, da coluna A até AU. NFS, RPS e
# SÉRIE receberam espaço extra para não exibir números maiores como ``####``.
LARGURAS_COLUNAS = (
    13.53125,
    14.3359375,
    20.42578125,
    18.0,
    18.0,
    12.0,
    24.65234375,
    62.95703125,
    19.26171875,
    21.94921875,
    21.64453125,
    17.375,
    21.8125,
    42.5546875,
    17.375,
    21.8125,
    61.83203125,
    126.421875,
    6.2734375,
    9.20703125,
    10.98828125,
    48.3359375,
    99.7421875,
    19.42578125,
    26.80859375,
    28.72265625,
    20.125,
    18.2578125,
    10.4609375,
    8.1484375,
    4.0078125,
    4.74609375,
    10.44140625,
    11.1015625,
    20.82421875,
    33.0625,
    18.8984375,
    13.2890625,
    25.51953125,
    30.125,
    27.1328125,
    15.4296875,
    27.7421875,
    31.3671875,
    13.8984375,
    5.29296875,
    26.98046875,
)

FORMATO_MOEDA = "R$ #,##0.00"
COLUNAS_MONETARIAS = (24, 25, 26, 27, 28, 30, 31, 32)

UF_POR_PREFIXO_IBGE = {
    "11": "RO",
    "12": "AC",
    "13": "AM",
    "14": "RR",
    "15": "PA",
    "16": "AP",
    "17": "TO",
    "21": "MA",
    "22": "PI",
    "23": "CE",
    "24": "RN",
    "25": "PB",
    "26": "PE",
    "27": "AL",
    "28": "SE",
    "29": "BA",
    "31": "MG",
    "32": "ES",
    "33": "RJ",
    "35": "SP",
    "41": "PR",
    "42": "SC",
    "43": "RS",
    "50": "MS",
    "51": "MT",
    "52": "GO",
    "53": "DF",
}

REGIMES_ESPECIAIS = {
    "0": "Nenhum",
    "1": "Cooperativa",
    "2": "Estimativa",
    "3": "Microempresa municipal",
    "4": "Notário ou registrador",
    "5": "Profissional autônomo",
    "6": "Sociedade de profissionais",
}

SITUACOES_ISSQN = {
    "1": "Tributada",
    "2": "Imunidade",
    "3": "Exportação de serviço",
    "4": "Não incidência",
}

RETENCOES_ISSQN = {
    "1": "Não",
    "2": "Tomador",
    "3": "Intermediário",
}


def _tag_local(elemento: ET.Element) -> str:
    return elemento.tag.split("}")[-1]


def _nomes_normalizados(nomes: Iterable[str]) -> set[str]:
    return {nome.casefold() for nome in nomes}


def _primeiro_elemento(
    raiz: ET.Element | None,
    nomes: Iterable[str],
    *,
    incluir_raiz: bool = True,
) -> ET.Element | None:
    if raiz is None:
        return None

    nomes_set = _nomes_normalizados(nomes)
    elementos = raiz.iter() if incluir_raiz else iter(raiz)
    for elemento in elementos:
        if _tag_local(elemento).casefold() in nomes_set:
            return elemento
    return None


def _filho_direto(raiz: ET.Element | None, nomes: Iterable[str]) -> ET.Element | None:
    if raiz is None:
        return None

    nomes_set = _nomes_normalizados(nomes)
    for filho in raiz:
        if _tag_local(filho).casefold() in nomes_set:
            return filho
    return None


def _texto_descendente(raiz: ET.Element | None, nomes: Iterable[str]) -> str:
    elemento = _primeiro_elemento(raiz, nomes)
    return (elemento.text or "").strip() if elemento is not None else ""


def _texto_direto(raiz: ET.Element | None, nomes: Iterable[str]) -> str:
    elemento = _filho_direto(raiz, nomes)
    return (elemento.text or "").strip() if elemento is not None else ""


def _atributo(raiz: ET.Element | None, nomes: Iterable[str]) -> str:
    if raiz is None:
        return ""

    nomes_set = _nomes_normalizados(nomes)
    for nome, valor in raiz.attrib.items():
        if nome.split("}")[-1].casefold() in nomes_set:
            return str(valor or "").strip()
    return ""


def _parse_data(valor: Any) -> dt.datetime | None:
    texto = str(valor or "").strip()
    if not texto:
        return None

    try:
        analisada = dt.datetime.fromisoformat(texto.replace("Z", "+00:00"))
        if isinstance(analisada, dt.datetime):
            return analisada
    except ValueError:
        pass

    for formato in (
        "%Y-%m-%d",
        "%d/%m/%Y %H:%M:%S",
        "%d/%m/%Y",
    ):
        try:
            analisada = dt.datetime.strptime(texto, formato)
            return analisada
        except ValueError:
            continue
    return None


def _formatar_data_hora(valor: Any) -> str:
    analisada = _parse_data(valor)
    return analisada.strftime("%d/%m/%Y %H:%M:%S") if analisada else ""


def _formatar_competencia(valor: Any) -> str:
    analisada = _parse_data(valor)
    return analisada.strftime("%m/%Y") if analisada else ""


def _decimal(valor: Any, *, zero_se_vazio: bool = False) -> float | str:
    texto = str(valor or "").strip()
    if not texto:
        return 0.0 if zero_se_vazio else ""

    texto = texto.replace("R$", "").replace(" ", "")
    if "," in texto and "." in texto:
        texto = texto.replace(".", "").replace(",", ".")
    else:
        texto = texto.replace(",", ".")

    try:
        return float(Decimal(texto))
    except (InvalidOperation, ValueError):
        return ""


def _formatar_aliquota(valor: Any) -> str:
    texto = str(valor or "").strip().replace("%", "").strip()
    if not texto:
        return ""

    try:
        numero = Decimal(texto.replace(",", "."))
    except InvalidOperation:
        return str(valor)
    return f"{numero:.2f}".replace(".", ",") + " %"


def _numero_ou_texto(valor: Any) -> int | str:
    texto = str(valor or "").strip()
    if texto.isdigit() and len(texto) <= 15:
        return int(texto)
    return texto


def _texto_excel_seguro(valor: Any) -> Any:
    """Evita que conteúdo vindo do XML seja interpretado como fórmula."""

    if not isinstance(valor, str):
        return valor
    if valor.startswith(("=", "+", "-", "@")):
        return "'" + valor
    return valor


def _documento(bloco: ET.Element | None) -> str:
    for tag in ("CNPJ", "CPF", "NIF"):
        valor = _texto_descendente(bloco, (tag,))
        if valor:
            return re.sub(r"\D", "", valor) or valor
    return ""


def _formatar_codigo_servico(valor: str) -> str:
    codigo = str(valor or "").strip()
    apenas_digitos = re.sub(r"\D", "", codigo)
    if len(apenas_digitos) == 6:
        return f"{apenas_digitos[:2]}.{apenas_digitos[2:4]}.{apenas_digitos[4:]}"
    return codigo


def _uf_por_codigo_municipio(codigo: str) -> str:
    digitos = re.sub(r"\D", "", str(codigo or ""))
    return UF_POR_PREFIXO_IBGE.get(digitos[:2], "")


def _formatar_local(nome: str, codigo_municipio: str, uf: str = "") -> str:
    nome = str(nome or "").strip()
    uf = str(uf or "").strip().upper() or _uf_por_codigo_municipio(codigo_municipio)
    if uf and nome:
        return f"{uf}/{nome.upper()}"
    return nome.upper() or uf


def _formatar_endereco(bloco: ET.Element | None) -> str:
    if bloco is None:
        return ""

    endereco = _primeiro_elemento(
        bloco,
        ("end", "enderNac", "endereco", "Endereco"),
        incluir_raiz=False,
    )
    if endereco is None:
        return ""

    logradouro = _texto_descendente(endereco, ("xLgr", "logradouro", "Logradouro"))
    numero = _texto_descendente(endereco, ("nro", "numero", "Numero"))
    bairro = _texto_descendente(endereco, ("xBairro", "bairro", "Bairro"))
    cep = re.sub(r"\D", "", _texto_descendente(endereco, ("CEP", "cep")))
    complemento = _texto_descendente(endereco, ("xCpl", "complemento", "Complemento"))
    municipio = _texto_descendente(endereco, ("xMun", "xMunicipio", "municipio"))
    codigo_municipio = _texto_descendente(endereco, ("cMun", "codigoMunicipio"))
    uf = _texto_descendente(endereco, ("UF", "uf")) or _uf_por_codigo_municipio(codigo_municipio)

    partes: list[str] = []
    primeira_parte = ", ".join(parte for parte in (logradouro, numero) if parte)
    if primeira_parte:
        partes.append(primeira_parte)
    if bairro:
        partes.append(bairro)
    if cep:
        partes.append(f"CEP {cep}")
    if complemento:
        partes.append(complemento)
    if municipio or uf:
        partes.append("/".join(parte for parte in (municipio, uf) if parte))
    return ", ".join(partes)


def _valor_ibs(ibscbs: ET.Element | None) -> float | str:
    valor_total = _texto_descendente(ibscbs, ("vIBS", "vIBSTot", "vTotIBS"))
    if valor_total:
        return _decimal(valor_total)

    componentes = [
        _decimal(_texto_descendente(ibscbs, ("vIBSUF",))),
        _decimal(_texto_descendente(ibscbs, ("vIBSMun",))),
    ]
    numeros = [valor for valor in componentes if isinstance(valor, float)]
    return sum(numeros) if numeros else ""


def _situacao_escrituracao(cstat: str, motivo_cancelamento: str, data_cancelamento: str) -> str:
    if motivo_cancelamento or data_cancelamento:
        return "Cancelada"
    if cstat == "100":
        return "Ativa"
    return cstat


def _chave_nfse_do_xml(root: ET.Element) -> str:
    inf_nfse = _primeiro_elemento(root, ("infNFSe", "InfNfse"))
    chave = (
        _atributo(inf_nfse, ("Id", "id"))
        or _texto_descendente(root, ("chNFSe", "ChaveNotaNacional", "chAcesso", "ChaveAcesso"))
    )
    digitos = re.sub(r"\D", "", chave)
    return digitos if len(digitos) >= 44 else chave.strip()


def _aplicar_eventos_cancelamento(
    registros: dict[str, dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Cruza eventos com notas pela chave e remove as linhas isoladas de evento."""

    cancelamentos: dict[str, dict[str, str]] = {}
    for registro in registros.values():
        if registro.get("tipo") != "EVENTO":
            continue
        root = registro.get("root")
        if not isinstance(root, ET.Element):
            try:
                root = ET.fromstring(str(registro.get("xml") or ""))
            except ET.ParseError:
                continue
        descricao_evento = _texto_descendente(
            root, ("xDesc", "DescricaoEvento", "descEvento")
        )
        motivo_evento = _texto_descendente(
            root, ("xMotivo", "xMotCanc", "MotivoCancelamento")
        )
        identificador_evento = _atributo(
            _primeiro_elemento(root, ("infEvento", "infPedReg")), ("Id", "id")
        )
        texto_evento = f"{descricao_evento} {identificador_evento}".casefold()
        if "cancel" not in texto_evento and "101101" not in identificador_evento:
            continue
        chave = _chave_nfse_do_xml(root)
        if not chave:
            continue
        cancelamentos[chave] = {
            "motivo": motivo_evento,
            "data": _texto_descendente(
                root,
                ("dhEvento", "dhRegEvento", "dhCancelamento", "DataHoraCancelamento"),
            ),
        }

    resultado: dict[str, dict[str, Any]] = {}
    for nsu, registro in registros.items():
        if registro.get("tipo") == "EVENTO":
            continue
        root = registro.get("root")
        if not isinstance(root, ET.Element):
            try:
                root = ET.fromstring(str(registro.get("xml") or ""))
            except ET.ParseError:
                resultado[nsu] = registro
                continue
        cancelamento = cancelamentos.get(_chave_nfse_do_xml(root))
        if cancelamento:
            registro = {
                **registro,
                "motivo_cancelamento_evento": cancelamento["motivo"],
                "data_cancelamento_evento": cancelamento["data"],
            }
        resultado[nsu] = registro
    return resultado


def _exigibilidade_issqn(trib_issqn: str, trib_mun: ET.Element | None) -> str:
    if _primeiro_elemento(trib_mun, ("exigSusp", "exigibilidadeSuspensa")) is not None:
        return "Suspensa"
    return {
        "1": "Exigível",
        "2": "Imune",
        "3": "Não incidência - exportação",
        "4": "Não incidência",
    }.get(trib_issqn, "")


def extrair_linha_relatorio(registro: dict[str, Any], nsu: str = "") -> list[Any]:
    """Converte um registro filtrado do backend em uma linha A:AU."""

    root = registro.get("root")
    if not isinstance(root, ET.Element):
        xml_texto = str(registro.get("xml") or "").strip()
        if not xml_texto:
            raise ValueError(f"NSU {nsu or '?'} sem XML para o relatório.")
        root = ET.fromstring(xml_texto)

    inf_nfse_encontrada = _primeiro_elemento(root, ("infNFSe",))
    inf_nfse = inf_nfse_encontrada if inf_nfse_encontrada is not None else root
    inf_dps = _primeiro_elemento(inf_nfse, ("infDPS",))

    emit = _filho_direto(inf_nfse, ("emit",))
    raiz_dps = inf_dps if inf_dps is not None else inf_nfse
    prest_dps = _primeiro_elemento(raiz_dps, ("prest", "prestador"))
    prest = emit if emit is not None else prest_dps
    toma = _primeiro_elemento(raiz_dps, ("toma", "tomador"))

    serv = _primeiro_elemento(raiz_dps, ("serv", "servico"))
    cserv = _primeiro_elemento(serv, ("cServ", "codigoServico"))
    loc_prest = _primeiro_elemento(serv, ("locPrest", "localPrestacao"))

    valores_nfse = _filho_direto(inf_nfse, ("valores", "ValoresNfse"))
    valores_dps = _filho_direto(inf_dps, ("valores", "ValoresDps"))
    vserv_prest = _primeiro_elemento(valores_dps, ("vServPrest", "valoresServico"))
    trib_mun = _primeiro_elemento(valores_dps, ("tribMun", "tributacaoMunicipal"))
    reg_trib = _primeiro_elemento(
        prest_dps if prest_dps is not None else prest,
        ("regTrib", "regimeTributario"),
    )
    ibscbs = _primeiro_elemento(raiz_dps, ("IBSCBS", "gIBSCBS"))

    competencia = (
        _texto_direto(inf_dps, ("dCompet", "Competencia", "DataCompetencia"))
        or str(registro.get("competencia_texto") or "").strip()
        or _texto_descendente(root, ("dCompet", "Competencia", "DataCompetencia"))
    )
    emissao = _texto_direto(inf_dps, ("dhEmi", "dEmi", "DataEmissao")) or _texto_descendente(
        root,
        ("dhEmi", "dEmi", "DataEmissao"),
    )
    if not emissao and registro.get("tag_data_usada") in {
        "dhEmi",
        "dEmi",
        "DataEmissao",
    }:
        emissao = registro.get("texto_data_usada") or ""

    numero_nfse = _texto_direto(inf_nfse, ("nNFSe", "NumeroNfse"))
    numero_dps = _texto_direto(inf_dps, ("nDPS", "nRPS", "NumeroRps"))
    serie = _texto_direto(inf_dps, ("serie", "serieRPS", "Serie"))

    codigo_municipio_prestacao = (
        _texto_descendente(loc_prest, ("cLocPrestacao", "cMun", "CodigoMunicipio"))
        or _texto_direto(inf_nfse, ("cLocPrestacao",))
    )
    nome_local_prestacao = _texto_direto(inf_nfse, ("xLocPrestacao",)) or _texto_descendente(
        loc_prest, ("xLocPrestacao", "xMun", "Municipio")
    )
    codigo_municipio_incidencia = _texto_direto(inf_nfse, ("cLocIncid",))
    nome_local_incidencia = _texto_direto(inf_nfse, ("xLocIncid",))

    codigo_servico = _texto_descendente(cserv, ("cTribNac", "ItemListaServico"))
    atividade = _texto_descendente(cserv, ("cTribMun", "CodigoTributacaoMunicipio"))
    descricao = _texto_direto(inf_nfse, ("xTribNac",)) or _texto_descendente(
        cserv, ("xTribNac", "DescricaoServico")
    )
    discriminacao = _texto_descendente(cserv, ("xDescServ", "Discriminacao"))

    trib_issqn = _texto_descendente(trib_mun, ("tribISSQN", "TributacaoIssqn"))
    retencao_issqn = _texto_descendente(trib_mun, ("tpRetISSQN", "IssRetido"))
    regime_especial = _texto_descendente(reg_trib, ("regEspTrib", "RegimeEspecialTributacao"))
    simples_nacional = _texto_descendente(reg_trib, ("opSimpNac", "OptanteSimplesNacional"))

    motivo_cancelamento = str(registro.get("motivo_cancelamento_evento") or "") or _texto_descendente(
        root, ("xMotivo", "xMotCanc", "MotivoCancelamento")
    )
    data_cancelamento = str(registro.get("data_cancelamento_evento") or "") or (
        _texto_descendente(root, ("dhEvento", "dhCancelamento", "DataHoraCancelamento"))
        if motivo_cancelamento
        else ""
    )

    chave = _atributo(inf_nfse, ("Id", "id")) or _texto_direto(
        inf_nfse,
        ("chNFSe", "chAcesso", "ChaveAcesso"),
    )
    nfse_substituida = _texto_descendente(
        inf_nfse,
        ("chNFSeSubst", "chSubstda", "nNFSeSubst", "NfseSubstituida"),
    )
    cstat = _texto_direto(inf_nfse, ("cStat", "SituacaoNfse"))
    data_insercao = registro.get("data_geracao_api") or _texto_direto(
        inf_nfse,
        ("dhProc", "DataHoraInsercao"),
    )

    linha = [
        {
            "PRESTADOR": "Prestador",
            "TOMADOR": "Tomador",
            "OUTROS_DO_LOTE": "Outros do lote",
            "EVENTO": "Evento",
            "NAO_IDENTIFICADO": "Não identificado",
        }.get(str(registro.get("tipo") or ""), str(registro.get("tipo") or "")),
        _formatar_competencia(competencia),
        _formatar_data_hora(emissao),
        _numero_ou_texto(numero_nfse),
        _numero_ou_texto(numero_dps),
        serie,
        _texto_descendente(inf_nfse, ("cVerif", "CodigoVerificacao")),
        chave,
        nfse_substituida,
        _formatar_local(nome_local_prestacao, codigo_municipio_prestacao),
        _formatar_local(nome_local_incidencia, codigo_municipio_incidencia),
        _documento(prest),
        _texto_descendente(prest, ("IM", "InscricaoMunicipal")),
        _texto_descendente(prest, ("xNome", "Nome", "RazaoSocial")),
        _documento(toma),
        _texto_descendente(toma, ("IM", "InscricaoMunicipal")),
        _texto_descendente(toma, ("xNome", "Nome", "RazaoSocial")),
        _formatar_endereco(toma),
        _texto_descendente(inf_dps, ("cObra", "inscImobFisc", "Obra")),
        _formatar_codigo_servico(codigo_servico),
        atividade,
        descricao,
        discriminacao,
        _decimal(
            _texto_descendente(
                vserv_prest if vserv_prest is not None else valores_dps,
                ("vServ", "ValorServicos"),
            )
        ),
        _decimal(_texto_descendente(valores_dps, ("vDescCond", "DescontoCondicionado")), zero_se_vazio=True),
        _decimal(_texto_descendente(valores_dps, ("vDescIncond", "DescontoIncondicionado")), zero_se_vazio=True),
        _decimal(_texto_descendente(valores_dps, ("vDedRed", "ValorDeducoes")), zero_se_vazio=True),
        _decimal(_texto_descendente(valores_nfse, ("vBC", "BaseCalculo")), zero_se_vazio=True),
        _formatar_aliquota(_texto_descendente(valores_nfse, ("pAliqAplic", "Aliquota"))),
        _decimal(_texto_descendente(valores_nfse, ("vISSQN", "ValorIss")), zero_se_vazio=True),
        _valor_ibs(ibscbs),
        _decimal(_texto_descendente(ibscbs, ("vCBS", "vCBSTot", "vTotCBS"))),
        SITUACOES_ISSQN.get(trib_issqn, trib_issqn),
        RETENCOES_ISSQN.get(retencao_issqn, retencao_issqn),
        _exigibilidade_issqn(trib_issqn, trib_mun),
        REGIMES_ESPECIAIS.get(regime_especial, regime_especial),
        "Sim" if simples_nacional in {"2", "3"} else "Não" if simples_nacional == "1" else simples_nacional,
        _texto_descendente(cserv, ("cNBS", "NBS")),
        _numero_ou_texto(
            _texto_descendente(
                ibscbs if ibscbs is not None else inf_dps,
                ("cIndOp", "indOp", "IndicadorOperacao"),
            )
        ),
        _texto_descendente(ibscbs, ("CST", "cSitTrib", "CodigoSituacaoTributaria")),
        _texto_descendente(ibscbs, ("cClassTrib", "ClassificacaoTributaria")),
        _situacao_escrituracao(cstat, motivo_cancelamento, data_cancelamento),
        motivo_cancelamento,
        _formatar_data_hora(data_cancelamento),
        "Substituição" if nfse_substituida else "Normal" if numero_nfse else "",
        _texto_descendente(inf_nfse, ("nDAM", "cDAM", "DAM")),
        _formatar_data_hora(data_insercao),
    ]

    if len(linha) != len(CABECALHOS_RELATORIO):
        raise RuntimeError("A linha do relatório não possui as 47 colunas esperadas.")
    if motivo_cancelamento or data_cancelamento:
        linha[23:28] = [0.0] * 5
        linha[28] = "0 %"
        linha[29] = 0.0
    return [_texto_excel_seguro(valor) for valor in linha]


def _chave_ordenacao(item: tuple[str, dict[str, Any]]) -> tuple[Any, str]:
    nsu, registro = item
    data = registro.get("data_emissao")
    return (data or dt.date.min, str(nsu))


def gerar_relatorio_excel(
    registros: dict[str, dict[str, Any]],
    caminho: str | Path,
) -> Path:
    """Gera uma planilha por empresa e troca o destino de forma atômica."""

    destino = Path(caminho)
    destino.parent.mkdir(parents=True, exist_ok=True)

    workbook = Workbook()
    planilha = workbook.active
    planilha.title = "ext"
    planilha.append(list(CABECALHOS_RELATORIO))

    registros_relatorio = _aplicar_eventos_cancelamento(registros)
    for nsu, registro in sorted(registros_relatorio.items(), key=_chave_ordenacao):
        planilha.append(extrair_linha_relatorio(registro, nsu))

    for indice, largura in enumerate(LARGURAS_COLUNAS, start=1):
        planilha.column_dimensions[get_column_letter(indice)].width = largura

    for linha in range(2, planilha.max_row + 1):
        for coluna in COLUNAS_MONETARIAS:
            planilha.cell(row=linha, column=coluna).number_format = FORMATO_MOEDA

    temporario: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            prefix=f".{destino.stem}_",
            suffix=".xlsx",
            dir=destino.parent,
            delete=False,
        ) as arquivo_temporario:
            temporario = Path(arquivo_temporario.name)

        workbook.save(temporario)
        temporario.replace(destino)
    finally:
        workbook.close()
        if temporario is not None:
            temporario.unlink(missing_ok=True)

    return destino
