"""
backend.py

Camada de integração entre a interface gráfica e o robô real.

Correções importantes desta versão:
- A interface e a execução usam o mesmo inventário de empresas/certificados em cache.
- O back-end bloqueia retorno de empresa que não foi selecionada na tela.
- O filtro de data agora usa a data da NFSe dentro do XML, preferindo dhEmi e depois dCompet.
- A classificação agora compara todos os documentos do certificado: CPF e CNPJ, quando existirem.
- O fallback por nome foi removido para evitar classificação indevida.
- A geração de PDF agora valida se o arquivo realmente foi criado e registra o erro completo no log.
- O relatório Excel é gerado por empresa com todos os documentos aprovados pelos filtros.
- A competência do relatório vem de dCompet e permanece separada da emissão.
"""

from __future__ import annotations

import base64
import datetime as dt
import gzip
import re
import shutil
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any, Callable

from openpyxl import Workbook

from adn_client import ADNRequests
from cert_read import CrossReader
from relatorio import gerar_relatorio_excel
from cnpj_registry import listar_cadastro_cnpjs

LogFunc = Callable[[str], None]
DOMINIO_NFSE_DIR = Path(r"Z:\Tributário_Gestão\ROTINAS AUTOMATICAS\NFSe")
DOMINIO_EVENTOS_NFSE_DIR = Path(
    r"Z:\Tributário_Gestão\ROTINAS AUTOMATICAS\NFSe - Eventos"
)
FUSO_UTC_MENOS_3 = dt.timezone(dt.timedelta(hours=-3))

# Cache em memória para garantir que a empresa selecionada na interface seja a
# mesma usada na execução. Sem isso, a tela carrega um CrossReader e a execução
# monta outro, o que pode causar inconsistência se a rede/normalização mudar.
_CR_CACHE: CrossReader | None = None


def _timestamp_utc_menos_3() -> str:
    return dt.datetime.now(FUSO_UTC_MENOS_3).strftime("%Y%m%d_%H%M%S_%f_UTC-3")


def _nome_relatorio_download() -> str:
    return f"Relatorio_de_Download_{_timestamp_utc_menos_3()}.xlsx"

# Quando True, XMLs retornados pela API que não têm o CNPJ consultado
# nem como prestador nem como tomador serão mantidos se passarem no filtro de data.
# Eles serão classificados como OUTROS_DO_LOTE e salvos em subpasta separada.
SALVAR_XMLS_NAO_RELACIONADOS = True

# Chaves de metadados que ficam no dicionário da empresa, mas não são NSU.
# O ADNRequests mantém CNPJ por compatibilidade e adiciona CPF/DOCUMENTOS
# para a classificação correta das notas.
CHAVES_METADATA_EMPRESA = {
    "CNPJ", "CPF", "DOCUMENTOS", "CERT_INFO", "ORIGEM_CONSULTA", "__meta__"
}


class LogWriter:
    """Captura prints antigos do projeto e envia para a caixa de log da interface."""

    def __init__(self, log: LogFunc):
        self.log = log
        self._buffer = ""

    def write(self, texto: str) -> None:
        self._buffer += texto
        while "\n" in self._buffer:
            linha, self._buffer = self._buffer.split("\n", 1)
            if linha.strip():
                self.log(linha.rstrip())

    def flush(self) -> None:
        if self._buffer.strip():
            self.log(self._buffer.rstrip())
        self._buffer = ""


def _log_padrao(mensagem: str) -> None:
    print(mensagem)


def _get_crossreader(log: LogFunc, force_refresh: bool = False) -> CrossReader:
    """Retorna um CrossReader já preparado para uso da UI/API."""

    global _CR_CACHE

    if _CR_CACHE is not None and not force_refresh:
        return _CR_CACHE

    log("Carregando empresas, senhas e certificados...")
    cr = CrossReader()
    with redirect_stdout(LogWriter(log)):
        cr.dict_for_ui()

    _CR_CACHE = cr
    return cr


def get_empresas_ui(log: LogFunc | None = None, force_refresh: bool = False) -> list[str]:
    """Carrega a lista de empresas válidas para a interface."""

    log = log or _log_padrao
    cr = _get_crossreader(log=log, force_refresh=force_refresh)
    empresas = sorted(cr.dict_from_normalizer.keys(), key=lambda nome: nome.upper())
    log(f"Empresas disponíveis carregadas: {len(empresas)}")
    return empresas


def _contar_documentos_empresa(registros: Any) -> int:
    if not isinstance(registros, dict):
        return 0
    return sum(1 for chave in registros if chave not in CHAVES_METADATA_EMPRESA)


def _resumir_consulta(
    xmls_brutos: dict[str, Any],
    empresas: list[str],
) -> dict[str, Any]:
    metadados: dict[str, dict[str, Any]] = {}

    for empresa in empresas:
        registros = xmls_brutos.get(empresa, {})
        documentos = _contar_documentos_empresa(registros)
        meta_origem = registros.get("__meta__", {}) if isinstance(registros, dict) else {}
        meta = dict(meta_origem) if isinstance(meta_origem, dict) else {}

        status = meta.get("status")
        if status not in {"sucesso", "sem_dados", "parcial", "falha"}:
            status = "sucesso" if documentos else "sem_dados"

        meta.setdefault("mensagem", "Consulta concluída.")
        meta.setdefault("codigo", None)
        meta.setdefault("http_status", None)
        meta["status"] = status
        meta["documentos_recebidos"] = documentos
        metadados[empresa] = meta

    statuses = [meta["status"] for meta in metadados.values()]
    if statuses and all(status == "falha" for status in statuses):
        status_geral = "falha"
    elif any(status in {"falha", "parcial"} for status in statuses):
        status_geral = "parcial"
    elif any(status == "sucesso" for status in statuses):
        status_geral = "sucesso"
    else:
        status_geral = "sem_dados"

    contagem = {
        status: sum(1 for meta in metadados.values() if meta["status"] == status)
        for status in ("sucesso", "sem_dados", "parcial", "falha")
    }

    return {
        "status": status_geral,
        "documentos_recebidos": sum(
            meta["documentos_recebidos"] for meta in metadados.values()
        ),
        "empresas": metadados,
        "contagem": contagem,
    }


def _resumo_vazio(consulta: dict[str, Any]) -> dict[str, Any]:
    erros_consulta = (
        consulta["contagem"]["falha"] + consulta["contagem"]["parcial"]
    )
    return {
        "xmls_gerados": 0,
        "pdfs_gerados": 0,
        "relatorios_gerados": 0,
        "erros": erros_consulta,
        "erros_consulta": erros_consulta,
        "erros_processamento": 0,
        "empresas_consulta": consulta["contagem"],
    }


def _resultado_backend(
    *,
    status: str,
    mensagem: str,
    motivo: str | None,
    resumo: dict[str, Any],
    consulta: dict[str, Any],
) -> dict[str, Any]:
    return {
        "status": status,
        "mensagem": mensagem,
        "motivo": motivo,
        "resumo": resumo,
        "empresas": consulta["empresas"],
    }


def _gerar_relatorio_consultas(
    xmls_brutos: dict[str, Any],
    empresas: list[str],
    diretorio: str,
) -> Path:
    """Gera o consolidado obrigatório da forma de acesso usada por empresa."""

    destino = Path(diretorio) / _nome_relatorio_download()
    destino.parent.mkdir(parents=True, exist_ok=True)
    workbook = Workbook()
    planilha = workbook.active
    planilha.title = "Consultas"
    planilha.append(
        ["EMPRESA", "CNPJ CONSULTA", "TIPO DE CONSULTA", "OBSERVAÇÃO"]
    )

    for empresa in empresas:
        registros = xmls_brutos.get(empresa, {})
        if not isinstance(registros, dict):
            registros = {}
        meta = registros.get("__meta__", {})
        if not isinstance(meta, dict):
            meta = {}
        origem = meta.get("origem_consulta")
        tipo_consulta = _tipo_consulta(origem)
        status = meta.get("status") or "falha"
        observacao = (
            "Sucesso"
            if status in {"sucesso", "sem_dados"}
            else str(meta.get("mensagem") or "Erro não identificado")
        )
        planilha.append(
            [
                empresa,
                registros.get("CNPJ") or "",
                tipo_consulta,
                observacao,
            ]
        )

    for coluna, largura in {
        "A": 55, "B": 20, "C": 22, "D": 75,
    }.items():
        planilha.column_dimensions[coluna].width = largura
    planilha.freeze_panes = "A2"
    planilha.auto_filter.ref = planilha.dimensions
    workbook.save(destino)
    workbook.close()
    return destino


def _tipo_consulta(origem: Any) -> str:
    return {
        "PROCURACAO_EFE": "Procuração",
        "CERTIFICADO_PROPRIO": "Certificado",
        "NAO_CONSULTADA": "Não consultada",
    }.get(origem, "Não consultada")


def executar_robo_backend(dados: dict[str, Any], log: LogFunc | None = None) -> dict[str, Any]:
    """Função principal chamada pela interface."""

    log = log or _log_padrao
    dados = _normalizar_dados(dados)
    _validar_dados(dados)

    empresas = dados["empresas"]
    log(f"Iniciando robô para {len(empresas)} empresa(s): {', '.join(empresas)}")

    xmls_brutos = _consultar_adn(empresas=empresas, log=log)
    consulta = _resumir_consulta(xmls_brutos=xmls_brutos, empresas=empresas)
    try:
        caminho_resultado = _gerar_relatorio_consultas(
            xmls_brutos, empresas, dados["diretorio"]
        )
        log(f"Relatório consolidado das consultas gerado: {caminho_resultado}")
        relatorio_consultas_gerado = 1
    except Exception as erro:
        log(f"[ERRO] Falha ao gerar relatório consolidado das consultas: {erro}")
        relatorio_consultas_gerado = 0

    if consulta["documentos_recebidos"] == 0:
        resumo = _resumo_vazio(consulta)
        resumo["relatorio_consultas_gerado"] = relatorio_consultas_gerado
        if consulta["status"] == "falha":
            status = "falha"
            mensagem = "A consulta falhou para todas as empresas selecionadas."
        elif consulta["status"] == "parcial":
            status = "parcial"
            mensagem = (
                "A consulta terminou parcialmente: ao menos uma empresa falhou, "
                "e as demais não retornaram documentos."
            )
        else:
            status = "sem_dados"
            mensagem = "Consulta concluída; nenhum documento novo foi localizado."

        log(mensagem)
        return _resultado_backend(
            status=status,
            mensagem=mensagem,
            motivo="consulta",
            resumo=resumo,
            consulta=consulta,
        )

    xmls_filtrados, resumo_filtro = _filtrar_e_decodificar_xmls(
        xmls_brutos=xmls_brutos,
        empresas_selecionadas=empresas,
        data_de=dados["data_de"],
        data_ate=dados["data_ate"],
        tipo_nota=dados["tipo_nota"],
        log=log,
        retornar_resumo=True,
        criterio_data=dados["criterio_data"],
    )

    if not xmls_filtrados:
        resumo = _resumo_vazio(consulta)
        resumo["relatorio_consultas_gerado"] = relatorio_consultas_gerado
        resumo["erros_processamento"] = resumo_filtro["erros_processamento"]
        resumo["erros"] += resumo_filtro["erros_processamento"]

        if resumo_filtro["erros_processamento"] == resumo_filtro["lidos"]:
            status = "falha"
            motivo = "processamento"
            mensagem = "Nenhum XML retornado pela API pôde ser processado."
        elif resumo_filtro["erros_processamento"] or consulta["status"] == "parcial":
            status = "parcial"
            motivo = "processamento" if resumo_filtro["erros_processamento"] else "consulta"
            mensagem = (
                "A execução terminou parcialmente e nenhum XML válido passou "
                "pelos filtros selecionados."
            )
        else:
            status = "sem_dados"
            motivo = "filtro"
            mensagem = "A API retornou dados, mas nenhum XML passou pelos filtros selecionados."

        log(mensagem)
        return _resultado_backend(
            status=status,
            mensagem=mensagem,
            motivo=motivo,
            resumo=resumo,
            consulta=consulta,
        )

    resumo = _salvar_arquivos(
        xmls_filtrados=xmls_filtrados,
        diretorio=dados["diretorio"],
        gerar_xml=dados["gerar_xml"],
        gerar_pdf=dados["gerar_pdf"],
        gerar_relatorio=dados["gerar_relatorio"],
        data_de=dados["data_de"],
        data_ate=dados["data_ate"],
        tipo_nota=dados["tipo_nota"],
        log=log,
    )

    # Mantém compatibilidade com integrações/testes que ainda devolvam o
    # resumo anterior sem a nova chave de relatório.
    resumo.setdefault("xmls_gerados", 0)
    resumo.setdefault("pdfs_gerados", 0)
    resumo.setdefault("relatorios_gerados", 0)
    resumo.setdefault("erros", 0)
    resumo["relatorio_consultas_gerado"] = relatorio_consultas_gerado

    gerados = (
        resumo["xmls_gerados"]
        + resumo["pdfs_gerados"]
        + resumo["relatorios_gerados"]
    )
    erros_gravacao = resumo["erros"]
    erros_consulta = consulta["contagem"]["falha"] + consulta["contagem"]["parcial"]
    erros_processamento = resumo_filtro["erros_processamento"]

    resumo["erros_consulta"] = erros_consulta
    resumo["erros_processamento"] = erros_processamento
    resumo["empresas_consulta"] = consulta["contagem"]
    resumo["erros"] = erros_gravacao + erros_consulta + erros_processamento

    if erros_gravacao and gerados == 0:
        status = "falha"
        motivo = "gravacao"
    elif erros_gravacao or erros_consulta or erros_processamento:
        status = "parcial"
        motivo = (
            "gravacao"
            if erros_gravacao
            else "processamento"
            if erros_processamento
            else "consulta"
        )
    else:
        status = "sucesso"
        motivo = None

    prefixo = {
        "sucesso": "Robô finalizado com sucesso.",
        "parcial": "Robô finalizado parcialmente.",
        "falha": "O robô não conseguiu gerar os arquivos solicitados.",
    }[status]
    mensagem = (
        f"{prefixo} "
        f"XMLs gerados: {resumo['xmls_gerados']} | "
        f"PDFs gerados: {resumo['pdfs_gerados']} | "
        f"Relatórios Excel: {resumo['relatorios_gerados']} | "
        f"Erros: {resumo['erros']}"
    )
    log(mensagem)

    return _resultado_backend(
        status=status,
        mensagem=mensagem,
        motivo=motivo,
        resumo=resumo,
        consulta=consulta,
    )


def _salvar_empresa_dominio(
    empresa: str,
    pasta: str,
    registros: dict[str, dict[str, Any]],
    data_de: str,
    data_ate: str,
    log: LogFunc,
) -> tuple[int, Path]:
    pasta = str(pasta or "").strip()
    if not pasta:
        raise ValueError("A coluna PASTA está vazia ou possui nome inválido.")
    nome_pasta = _nome_seguro(pasta)
    if nome_pasta in {".", ".."}:
        raise ValueError("A coluna PASTA não pode apontar para fora da pasta padrão.")
    if nome_pasta.casefold() == "resultado_prestadas_dominio.xlsx":
        raise ValueError("A coluna PASTA conflita com o nome do relatório geral.")
    numero_pasta = re.match(r"^\s*(\d+)\s*-", pasta)
    if not numero_pasta:
        raise ValueError(
            "A coluna PASTA deve começar com um número seguido de '-' "
            "para gerar o nome do relatório do Domínio."
        )
    inicio_periodo = _parse_data_br(data_de)
    fim_periodo = _parse_data_br(data_ate)
    if (inicio_periodo.year, inicio_periodo.month) != (
        fim_periodo.year,
        fim_periodo.month,
    ):
        raise ValueError(
            "O processamento para o Domínio deve usar datas do mesmo mês."
        )
    pasta_periodo = inicio_periodo.strftime("%m%Y")

    def preparar_destino(raiz_configurada: Path) -> Path:
        raiz = raiz_configurada.resolve()
        pasta_empresa = raiz / nome_pasta
        empresa_resolvida = pasta_empresa.resolve()
        if empresa_resolvida.parent != raiz:
            raise ValueError("A pasta de destino deve ser uma subpasta direta do caminho padrão.")
        if pasta_empresa.is_symlink():
            raise ValueError("A pasta de destino não pode ser um link simbólico.")
        if pasta_empresa.exists() and not pasta_empresa.is_dir():
            raise ValueError("Já existe um arquivo com o nome da pasta da empresa.")
        destino = pasta_empresa / pasta_periodo
        destino_resolvido = destino.resolve()
        if destino_resolvido.parent != empresa_resolvida:
            raise ValueError("A pasta do período deve ficar dentro da pasta da empresa.")
        if destino.is_symlink():
            raise ValueError("A pasta do período não pode ser um link simbólico.")
        if destino.exists():
            if not destino.is_dir():
                raise ValueError("Já existe um arquivo com o nome da pasta do período.")
            shutil.rmtree(destino)
        destino.mkdir(parents=True, exist_ok=True)
        return destino

    destino_notas = preparar_destino(DOMINIO_NFSE_DIR)
    destino_eventos = preparar_destino(DOMINIO_EVENTOS_NFSE_DIR)
    xmls = 0
    timestamp = _timestamp_utc_menos_3()
    grupos = {
        "PRESTADOR": ("Prestadas", {}),
        "EVENTO": ("Eventos", {}),
    }
    for nsu, registro in registros.items():
        tipo = str(registro.get("tipo") or "")
        if tipo in grupos:
            grupos[tipo][1][nsu] = registro

    zips_criados: list[str] = []
    for tipo, (rotulo, registros_tipo) in grupos.items():
        if not registros_tipo:
            continue
        destino_tipo = destino_eventos if tipo == "EVENTO" else destino_notas
        caminho_zip = destino_tipo / f"XMLs_{rotulo}_{timestamp}.zip"
        with zipfile.ZipFile(
            caminho_zip, "x", compression=zipfile.ZIP_DEFLATED
        ) as arquivo_zip:
            for nsu, registro in registros_tipo.items():
                data_documento = registro.get("data_documento") or registro.get("data_emissao")
                if not isinstance(data_documento, (dt.date, dt.datetime)):
                    raise ValueError(f"NSU {nsu} sem data válida para compor o arquivo do Domínio.")
                data_txt = data_documento.strftime("%Y%m%d")
                numero = _nome_seguro(registro.get("numero_nfse") or "SEM_NUMERO", limite=40)
                if tipo == "EVENTO":
                    nome = f"{data_txt}_EVENTO_NFSe_{numero}_NSU_{_nome_seguro(nsu, limite=40)}.xml"
                else:
                    nome = f"{data_txt}_NFSe_{numero}_NSU_{_nome_seguro(nsu, limite=40)}.xml"
                arquivo_zip.writestr(nome, registro["xml"].encode("utf-8"))
                xmls += 1
        zips_criados.append(caminho_zip.name)

    competencia = inicio_periodo.strftime("%Y-%m")
    relatorio = destino_notas / f"relatorio_{numero_pasta.group(1)}_{competencia}.xlsx"
    gerar_relatorio_excel(registros, relatorio)
    log(
        f"[DOMÍNIO] {empresa}: {xmls} XML(s) compactados em {', '.join(zips_criados)} "
        f"e relatório salvos nas estruturas NFSe e Eventos-NFSe."
    )
    return xmls, relatorio


def _gerar_resultado_dominio(resultados: list[dict[str, str]]) -> Path:
    DOMINIO_NFSE_DIR.mkdir(parents=True, exist_ok=True)
    destino = DOMINIO_NFSE_DIR / _nome_relatorio_download()
    workbook = Workbook()
    planilha = workbook.active
    planilha.title = "Resultado"
    planilha.append(["CNPJ", "RAZÃO SOCIAL", "STATUS", "TIPO DE CONSULTA"])
    for resultado in resultados:
        planilha.append(
            [
                resultado["cnpj"],
                resultado["empresa"],
                resultado["status"],
                resultado["tipo_consulta"],
            ]
        )
    for coluna, largura in {"A": 20, "B": 65, "C": 85, "D": 22}.items():
        planilha.column_dimensions[coluna].width = largura
    planilha.freeze_panes = "A2"
    planilha.auto_filter.ref = planilha.dimensions
    workbook.save(destino)
    workbook.close()
    return destino


def executar_prestadas_dominio_backend(
    dados: dict[str, Any], log: LogFunc | None = None
) -> dict[str, Any]:
    """Baixa somente NFS-e prestadas para a estrutura consumida pelo Domínio."""

    log = log or _log_padrao
    empresas = [str(e).strip() for e in dados.get("empresas", []) if str(e).strip()]
    data_de = str(dados.get("data_de") or "").strip()
    data_ate = str(dados.get("data_ate") or "").strip()
    if not empresas:
        raise ValueError("Selecione pelo menos uma empresa.")
    if _parse_data_br(data_de) > _parse_data_br(data_ate):
        raise ValueError("A data inicial não pode ser maior que a data final.")
    inicio_periodo = _parse_data_br(data_de)
    fim_periodo = _parse_data_br(data_ate)
    if (inicio_periodo.year, inicio_periodo.month) != (
        fim_periodo.year,
        fim_periodo.month,
    ):
        raise ValueError(
            "Para o Domínio, selecione uma data inicial e final dentro do mesmo mês."
        )

    cadastro = {registro["nome"]: registro for registro in listar_cadastro_cnpjs()}
    resultados_por_empresa: dict[str, dict[str, str]] = {}
    elegiveis: list[str] = []
    for empresa in empresas:
        registro = cadastro.get(empresa, {})
        cnpj = re.sub(r"\D", "", registro.get("cnpj", ""))
        pasta = str(registro.get("pasta") or "").strip()
        resultado = {
            "empresa": empresa,
            "cnpj": cnpj,
            "status": "",
            "tipo_consulta": "Não consultada",
        }
        if len(cnpj) != 14:
            resultado["status"] = "Erro: CNPJ não localizado no cadastro."
        elif not pasta:
            resultado["status"] = "Erro: coluna PASTA não preenchida no cadastro."
        else:
            elegiveis.append(empresa)
        resultados_por_empresa[empresa] = resultado

    if elegiveis:
        empresas_por_pasta: dict[str, list[str]] = {}
        for empresa in elegiveis:
            nome_pasta = _nome_seguro(cadastro[empresa]["pasta"])
            empresas_por_pasta.setdefault(nome_pasta.casefold(), []).append(empresa)
        pastas_duplicadas = {
            nome_pasta
            for nome_pasta, empresas_pasta in empresas_por_pasta.items()
            if len(empresas_pasta) > 1
        }
        for empresa in elegiveis:
            if _nome_seguro(cadastro[empresa]["pasta"]).casefold() in pastas_duplicadas:
                resultados_por_empresa[empresa]["status"] = (
                    "Erro: a mesma PASTA está associada a mais de uma empresa selecionada."
                )
        elegiveis = [
            empresa
            for empresa in elegiveis
            if _nome_seguro(cadastro[empresa]["pasta"]).casefold()
            not in pastas_duplicadas
        ]

    if elegiveis:
        log(f"[DOMÍNIO] Consultando {len(elegiveis)} empresa(s), somente notas prestadas.")
        xmls_brutos = _consultar_adn(empresas=elegiveis, log=log)
        filtrados, resumo_filtro = _filtrar_e_decodificar_xmls(
            xmls_brutos=xmls_brutos,
            empresas_selecionadas=elegiveis,
            data_de=data_de,
            data_ate=data_ate,
            tipo_nota="Emitidas",
            log=log,
            retornar_resumo=True,
            criterio_data="Competência",
        )
        # Esta modalidade leva as notas prestadas e seus eventos oficiais.
        # Notas recebidas e documentos sem relação comprovada continuam fora.
        documentos_dominio = {
            empresa: {
                nsu: registro
                for nsu, registro in registros.items()
                if registro.get("tipo") in {"PRESTADOR", "EVENTO"}
            }
            for empresa, registros in filtrados.items()
        }

        for empresa in elegiveis:
            meta = xmls_brutos.get(empresa, {}).get("__meta__", {})
            resultados_por_empresa[empresa]["tipo_consulta"] = _tipo_consulta(
                meta.get("origem_consulta")
            )
            status_consulta = meta.get("status")
            if status_consulta == "falha":
                resultados_por_empresa[empresa]["status"] = (
                    "Erro: " + str(meta.get("mensagem") or "falha na consulta ao ADN.")
                )
                continue
            registro_cadastro = cadastro[empresa]
            try:
                _salvar_empresa_dominio(
                    empresa,
                    registro_cadastro["pasta"],
                    documentos_dominio.get(empresa, {}),
                    data_de,
                    data_ate,
                    log,
                )
                if status_consulta == "parcial":
                    resultados_por_empresa[empresa]["status"] = (
                        "Erro parcial: " + str(meta.get("mensagem") or "consulta incompleta.")
                    )
                else:
                    resultados_por_empresa[empresa]["status"] = "Sucesso"
            except Exception as erro:
                resultados_por_empresa[empresa]["status"] = f"Erro ao salvar: {erro}"

    resultados = [resultados_por_empresa[empresa] for empresa in empresas]
    caminho_resultado = _gerar_resultado_dominio(resultados)
    erros = sum(resultado["status"].startswith("Erro") for resultado in resultados)
    status = "sucesso" if not erros else "falha" if erros == len(resultados) else "parcial"
    mensagem = (
        f"Processamento para o Domínio concluído. "
        f"Sucessos: {len(resultados) - erros} | Erros: {erros}.\n\n"
        f"Relatório: {caminho_resultado}"
    )
    log(mensagem)
    return {
        "status": status,
        "mensagem": mensagem,
        "motivo": "dominio" if erros else None,
        "resumo": {"sucessos": len(resultados) - erros, "erros": erros},
        "empresas": {resultado["empresa"]: resultado for resultado in resultados},
    }


def _consultar_adn(empresas: list[str], log: LogFunc) -> dict[str, Any]:
    """Executa a consulta real usando ADNRequests, reaproveitando o CrossReader da UI."""

    cr = _get_crossreader(log=log, force_refresh=False)

    empresas_disponiveis = set(cr.dict_from_normalizer.keys())
    empresas_invalidas = [empresa for empresa in empresas if empresa not in empresas_disponiveis]

    if empresas_invalidas:
        log("Algumas empresas selecionadas não estavam mais no cache. Recarregando lista...")
        cr = _get_crossreader(log=log, force_refresh=True)
        empresas_disponiveis = set(cr.dict_from_normalizer.keys())
        empresas_invalidas = [empresa for empresa in empresas if empresa not in empresas_disponiveis]

    if empresas_invalidas:
        raise ValueError(
            "Empresa(s) selecionada(s) não encontrada(s) no back-end: "
            + ", ".join(empresas_invalidas)
        )

    log("Consultando API ADN/NFSe...")
    with redirect_stdout(LogWriter(log)):
        requester = ADNRequests(cr)
        retorno = requester.request(empresas=empresas)

    # Proteção crítica: se por qualquer motivo a API/request devolver uma chave
    # diferente da seleção da tela, essa chave não será salva em pasta errada.
    empresas_set = set(empresas)
    extras = [empresa for empresa in retorno if empresa not in empresas_set]
    if extras:
        log(
            "[AVISO] A consulta retornou empresa(s) não selecionada(s) e elas foram ignoradas: "
            + ", ".join(extras)
        )

    filtrado = {empresa: dados for empresa, dados in retorno.items() if empresa in empresas_set}
    for empresa in empresas:
        if empresa not in filtrado:
            filtrado[empresa] = {
                "__meta__": {
                    "status": "falha",
                    "mensagem": "A camada de consulta não retornou dados nem estado para a empresa.",
                    "codigo": "SEM_RETORNO_CLIENTE",
                    "http_status": None,
                    "documentos_recebidos": 0,
                    "ultimo_nsu": None,
                }
            }

    return filtrado


def _as_bool(valor: Any) -> bool:
    if isinstance(valor, bool):
        return valor
    if isinstance(valor, (int, float)):
        return bool(valor)
    if isinstance(valor, str):
        return valor.strip().lower() in {"1", "true", "sim", "s", "yes", "y"}
    return bool(valor)


def _normalizar_dados(dados: dict[str, Any]) -> dict[str, Any]:
    return {
        "empresas": [str(e).strip() for e in list(dados.get("empresas") or []) if str(e).strip()],
        "data_de": str(dados.get("data_de") or "").strip(),
        "data_ate": str(dados.get("data_ate") or "").strip(),
        "gerar_xml": _as_bool(dados.get("gerar_xml")),
        "gerar_pdf": _as_bool(dados.get("gerar_pdf")),
        "gerar_relatorio": _as_bool(dados.get("gerar_relatorio")),
        "tipo_nota": str(dados.get("tipo_nota") or "Ambas").strip(),
        "criterio_data": str(dados.get("criterio_data") or "Emissão").strip(),
        "diretorio": str(dados.get("diretorio") or "").strip(),
    }


def _validar_dados(dados: dict[str, Any]) -> None:
    if not dados["empresas"]:
        raise ValueError("Selecione pelo menos uma empresa.")
    if not any(
        (dados["gerar_xml"], dados["gerar_pdf"], dados["gerar_relatorio"])
    ):
        raise ValueError("Selecione XML, PDF e/ou relatório Excel.")
    if not dados["diretorio"]:
        raise ValueError("Selecione um diretório de saída.")

    data_de = _parse_data_br(dados["data_de"])
    data_ate = _parse_data_br(dados["data_ate"])
    if data_de > data_ate:
        raise ValueError("A data inicial não pode ser maior que a data final.")

    if dados["tipo_nota"] not in ("Emitidas", "Recebidas", "Ambas"):
        raise ValueError("Tipo de nota inválido. Use Emitidas, Recebidas ou Ambas.")
    if dados["criterio_data"] not in ("Emissão", "Competência"):
        raise ValueError("Filtro de período inválido. Use Emissão ou Competência.")


def _parse_data_br(data: str) -> dt.date:
    return dt.datetime.strptime(data, "%d/%m/%Y").date()


def _parse_data_qualquer(data: str) -> dt.date:
    """Converte datas da API/XML para date, aceitando timezone ISO."""

    data = str(data or "").strip()
    if not data:
        raise ValueError("data vazia")

    # fromisoformat entende: 2026-01-03, 2026-01-03T05:07:47-03:00 etc.
    try:
        return dt.datetime.fromisoformat(data.replace("Z", "+00:00")).date()
    except ValueError:
        pass

    formatos = [
        "%Y-%m-%dT%H:%M:%S.%f",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d",
        "%d/%m/%Y %H:%M:%S",
        "%d/%m/%Y",
    ]

    for formato in formatos:
        try:
            return dt.datetime.strptime(data, formato).date()
        except ValueError:
            pass

    raise ValueError(f"Formato de data não reconhecido: {data}")


def _extrair_xml_base64_e_data(conteudo_nsu: Any) -> tuple[str | None, str | None]:
    if isinstance(conteudo_nsu, (tuple, list)):
        xml_base64 = conteudo_nsu[0] if len(conteudo_nsu) > 0 else None
        data_geracao = conteudo_nsu[1] if len(conteudo_nsu) > 1 else None
        return xml_base64, data_geracao
    if isinstance(conteudo_nsu, dict):
        return conteudo_nsu.get("ArquivoXml"), conteudo_nsu.get("DataHoraGeracao")
    return None, None


def _decode_xml(xml_base64: str) -> tuple[str, ET.Element]:
    bytes_xml = base64.b64decode(xml_base64)
    try:
        bytes_xml = gzip.decompress(bytes_xml)
    except gzip.BadGzipFile:
        pass
    xml_texto = bytes_xml.decode("utf-8")
    root = ET.fromstring(xml_texto)
    return xml_texto, root


def _tag_local(elemento: ET.Element) -> str:
    return elemento.tag.split("}")[-1]


def _texto_primeira_tag(root: ET.Element, nomes: tuple[str, ...]) -> str | None:
    nomes_set = set(nomes)
    for elemento in root.iter():
        if _tag_local(elemento) in nomes_set:
            texto = (elemento.text or "").strip()
            if texto:
                return texto
    return None


def _classificar_documento_xml(root: ET.Element) -> str:
    """Distingue notas, eventos e documentos desconhecidos do lote ADN."""

    tags = {_tag_local(elemento).casefold() for elemento in root.iter()}
    if any("evento" in tag for tag in tags) or tags.intersection(
        {"dhevento", "dhregevento", "dhcancelamento", "datahoraevento"}
    ):
        return "EVENTO"
    if tags.intersection({"nfse", "infnfse", "dps", "infdps", "compnfse"}):
        return "NFSE"
    return "NAO_IDENTIFICADO"


def _extrair_data_evento_xml(root: ET.Element) -> tuple[dt.date, str, str]:
    """Extrai a data própria de um evento, sem confundi-la com emissão da nota."""

    for tag in (
        "dhEvento",
        "dhRegEvento",
        "dhCancelamento",
        "DataHoraEvento",
        "DataHoraCancelamento",
        "dEvento",
        "DataEvento",
    ):
        texto = _texto_primeira_tag(root, (tag,))
        if texto:
            return _parse_data_qualquer(texto), tag, texto
    raise ValueError("Não encontrei uma data própria do evento no XML.")


def _extrair_data_emissao_xml(root: ET.Element) -> tuple[dt.date, str, str]:
    """
    Retorna a data da nota dentro do XML.

    Prioridade:
    1. dhEmi   -> data/hora de emissão da DPS/NFSe
    2. dEmi / DataEmissao
    """

    for tag in ("dhEmi", "dEmi", "DataEmissao"):
        texto = _texto_primeira_tag(root, (tag,))
        if texto:
            return _parse_data_qualquer(texto), tag, texto
    raise ValueError("Não encontrei dhEmi, dEmi ou DataEmissao no XML.")


def _extrair_competencia_xml(root: ET.Element) -> tuple[dt.date | None, str | None]:
    """Extrai a competência fiscal sem inferi-la a partir da emissão.

    ``dCompet`` e ``dhEmi`` têm significados diferentes no leiaute nacional.
    Quando a competência não vier no XML, o relatório deixa a célula vazia.
    """

    texto = _texto_primeira_tag(
        root,
        ("dCompet", "Competencia", "DataCompetencia"),
    )
    if not texto:
        return None, None
    return _parse_data_qualquer(texto), texto


def _extrair_numero_nfse(root: ET.Element) -> str | None:
    return _texto_primeira_tag(root, ("nNFSe", "nDFSe", "nDPS"))


def _extrair_chave_nfse(root: ET.Element) -> str:
    inf_nfse = next(
        (elemento for elemento in root.iter() if _tag_local(elemento) == "infNFSe"),
        None,
    )
    chave = ""
    if inf_nfse is not None:
        chave = str(inf_nfse.attrib.get("Id") or inf_nfse.attrib.get("id") or "")
    chave = chave or str(
        _texto_primeira_tag(root, ("chNFSe", "ChaveNotaNacional", "chAcesso", "ChaveAcesso"))
        or ""
    )
    digitos = re.sub(r"\D", "", chave)
    return digitos if len(digitos) >= 44 else chave.strip()


def _normalizar_documento(valor: Any) -> str | None:
    """Remove máscara e aceita apenas CPF com 11 dígitos ou CNPJ com 14."""

    doc = re.sub(r"\D", "", str(valor or ""))
    return doc if len(doc) in (11, 14) else None


def _adicionar_documento(lista: list[str], valor: Any) -> None:
    doc = _normalizar_documento(valor)
    if doc and doc not in lista:
        lista.append(doc)


def _documentos_de_valor(valor: Any) -> list[str]:
    """
    Normaliza documentos vindos como string, lista, tupla, set ou None.
    Retorna sempre uma lista sem duplicados.
    """

    documentos: list[str] = []

    if isinstance(valor, (list, tuple, set)):
        for item in valor:
            _adicionar_documento(documentos, item)
    else:
        _adicionar_documento(documentos, valor)

    return documentos


def _documentos_de_registro_empresa(registros: dict[str, Any]) -> list[str]:
    """Pega CPF/CNPJ no nível da empresa retornado pelo ADNRequests."""

    documentos: list[str] = []

    for chave in ("DOCUMENTOS", "Documentos", "DocumentosComparacao"):
        for doc in _documentos_de_valor(registros.get(chave)):
            _adicionar_documento(documentos, doc)

    for chave in ("CPF", "Cpf", "CNPJ", "Cnpj", "DocumentoPrincipal", "DocumentoConsulta"):
        _adicionar_documento(documentos, registros.get(chave))

    return documentos


def _documentos_de_nsu(conteudo_nsu: Any, documentos_empresa: list[str]) -> list[str]:
    """
    Pega CPF/CNPJ no nível do NSU.

    A versão nova do ADNRequests salva CPF, CNPJ e DocumentosComparacao em cada
    NSU. A versão antiga salvava apenas tuple, então mantemos fallback para os
    documentos no nível da empresa.
    """

    documentos: list[str] = []

    if isinstance(conteudo_nsu, dict):
        for chave in ("DocumentosComparacao", "DOCUMENTOS", "Documentos"):
            for doc in _documentos_de_valor(conteudo_nsu.get(chave)):
                _adicionar_documento(documentos, doc)

        for chave in ("CPF", "Cpf", "CNPJ", "Cnpj", "DocumentoPrincipal", "DocumentoConsulta", "CnpjConsultaEnviado"):
            _adicionar_documento(documentos, conteudo_nsu.get(chave))

    for doc in documentos_empresa:
        _adicionar_documento(documentos, doc)

    return documentos


def _extrair_info_bloco(root: ET.Element, bloco: str) -> tuple[str | None, str | None]:
    """Extrai documento e nome do bloco prestador ou tomador do XML."""

    tags_nome = (
        "xNome",
        "Nome",
        "nome",
        "NomeEmpresarial",
        "xNomeEmp",
        "xNomePrestador",
        "xNomeTomador",
    )

    for elemento in root.iter():
        if _tag_local(elemento) != bloco:
            continue

        documento = None
        nome = None

        for filho in elemento.iter():
            tag = _tag_local(filho)
            texto = (filho.text or "").strip()

            if not documento and tag in ("CPF", "CNPJ", "NIF"):
                doc = _normalizar_documento(texto)
                if doc:
                    documento = doc

            if not nome and tag in tags_nome and texto:
                nome = texto

        return documento, nome

    return None, None


def _extrair_doc_bloco(root: ET.Element, bloco: str) -> str | None:
    documento, _ = _extrair_info_bloco(root, bloco)
    return documento


def _classificar_tipo_nota(
    root: ET.Element,
    documentos: Any,
) -> tuple[str, str | None, str | None, str | None, str | None, str]:
    """
    Classifica se o XML é emitido, recebido ou apenas veio no lote.

    Regra atual, sem fallback por nome:
    - Se qualquer documento do certificado bater com o prestador: PRESTADOR.
    - Se qualquer documento do certificado bater com o tomador: TOMADOR.
    - Se não bater CPF nem CNPJ: NAO_ENCONTRADO.

    Isso resolve o caso da Maira:
    Certificado: CPF 27375585814 e CNPJ 36005556000118.
    XML: tomador 27375585814.
    Resultado: TOMADOR / Recebidas.
    """

    documentos_validos = _documentos_de_valor(documentos)

    prestador, nome_prestador = _extrair_info_bloco(root, "prest")
    tomador, nome_tomador = _extrair_info_bloco(root, "toma")

    if not documentos_validos:
        return "DOCUMENTO_INVALIDO", prestador, tomador, nome_prestador, nome_tomador, "sem_documento_valido"

    for doc in documentos_validos:
        if doc == prestador:
            return "PRESTADOR", prestador, tomador, nome_prestador, nome_tomador, f"documento:{doc}"

    for doc in documentos_validos:
        if doc == tomador:
            return "TOMADOR", prestador, tomador, nome_prestador, nome_tomador, f"documento:{doc}"

    return "NAO_ENCONTRADO", prestador, tomador, nome_prestador, nome_tomador, "sem_match_documentos"


def _tipo_interface_para_backend(tipo_nota: str) -> str | None:
    return {"Emitidas": "PRESTADOR", "Recebidas": "TOMADOR", "Ambas": None}[tipo_nota]


def _filtrar_e_decodificar_xmls(
    xmls_brutos: dict[str, Any],
    empresas_selecionadas: list[str],
    data_de: str,
    data_ate: str,
    tipo_nota: str,
    log: LogFunc,
    retornar_resumo: bool = False,
    criterio_data: str = "Emissão",
) -> dict[str, dict[str, Any]] | tuple[dict[str, dict[str, Any]], dict[str, int]]:
    inicio = _parse_data_br(data_de)
    fim = _parse_data_br(data_ate)
    tipo_esperado = _tipo_interface_para_backend(tipo_nota)
    selecionadas = set(empresas_selecionadas)
    if criterio_data not in {"Emissão", "Competência"}:
        raise ValueError("Critério de data inválido. Use Emissão ou Competência.")

    filtrados: dict[str, dict[str, Any]] = {}
    eventos_posteriores: dict[str, dict[str, dict[str, Any]]] = {}

    total_lidos = 0
    total_fora_data = 0
    total_fora_tipo = 0
    total_nao_pertence = 0
    total_erros_processamento = 0

    for empresa, registros in xmls_brutos.items():
        if empresa not in selecionadas:
            log(f"[PULADO] Retorno ignorado porque a empresa não foi selecionada: {empresa}")
            continue

        if not isinstance(registros, dict):
            log(f"[PULADO] {empresa}: retorno em formato inválido: {type(registros).__name__}")
            total_erros_processamento += 1
            continue

        documentos_empresa = _documentos_de_registro_empresa(registros)
        documentos_empresa_txt = ", ".join(documentos_empresa) if documentos_empresa else "nenhum"

        for nsu, conteudo_nsu in registros.items():
            if nsu in CHAVES_METADATA_EMPRESA:
                continue

            total_lidos += 1
            xml_base64, data_geracao_txt = _extrair_xml_base64_e_data(conteudo_nsu)

            if not xml_base64:
                log(f"[PULADO] {empresa} | NSU {nsu}: XML ausente.")
                total_erros_processamento += 1
                continue

            try:
                xml_texto, root = _decode_xml(xml_base64)
            except Exception as erro:
                log(f"[PULADO] {empresa} | NSU {nsu}: erro ao decodificar XML: {erro}")
                total_erros_processamento += 1
                continue

            classe_documento = _classificar_documento_xml(root)
            data_emissao = None
            competencia = None
            competencia_texto = None
            tag_data = None
            texto_data = None

            if classe_documento == "EVENTO":
                try:
                    data_documento, tag_data, texto_data = _extrair_data_evento_xml(root)
                except Exception as erro:
                    log(f"[PULADO] {empresa} | NSU {nsu}: erro ao extrair data do evento: {erro}")
                    total_erros_processamento += 1
                    continue
            elif classe_documento == "NFSE":
                try:
                    data_emissao, tag_data, texto_data = _extrair_data_emissao_xml(root)
                    data_documento = data_emissao
                except Exception as erro:
                    log(f"[PULADO] {empresa} | NSU {nsu}: erro ao extrair data da nota: {erro}")
                    total_erros_processamento += 1
                    continue
            else:
                try:
                    data_documento = _parse_data_qualquer(data_geracao_txt)
                    tag_data = "DataHoraGeracao"
                    texto_data = str(data_geracao_txt or "")
                except Exception as erro:
                    log(
                        f"[PULADO] {empresa} | NSU {nsu}: XML não identificado e "
                        f"sem DataHoraGeracao válida: {erro}"
                    )
                    total_erros_processamento += 1
                    continue

            if classe_documento == "NFSE":
                try:
                    competencia, competencia_texto = _extrair_competencia_xml(root)
                except Exception as erro:
                    log(
                        f"[AVISO] {empresa} | NSU {nsu}: competência inválida no XML; "
                        f"o campo ficará vazio no relatório: {erro}"
                    )

            data_filtro = (
                competencia if classe_documento == "NFSE" and criterio_data == "Competência"
                else data_documento
            )
            registro_especial = None
            if classe_documento in {"EVENTO", "NAO_IDENTIFICADO"}:
                rotulo = "EVENTO" if classe_documento == "EVENTO" else "NAO_IDENTIFICADO"
                registro_especial = {
                    "xml": xml_texto,
                    "root": root,
                    "data_geracao_api": data_geracao_txt,
                    "data_documento": data_documento,
                    "data_emissao": None,
                    "competencia": None,
                    "competencia_texto": None,
                    "tag_data_usada": tag_data,
                    "texto_data_usada": texto_data,
                    "tipo": classe_documento,
                    "documentos_consulta": _documentos_de_nsu(conteudo_nsu, documentos_empresa),
                    "cnpj_consulta": registros.get("CNPJ"),
                    "cpf_consulta": registros.get("CPF"),
                    "cnpj_prestador": None,
                    "cnpj_tomador": None,
                    "nome_prestador": None,
                    "nome_tomador": None,
                    "criterio_classificacao": rotulo.lower(),
                    "numero_nfse": _extrair_numero_nfse(root),
                }
            if data_filtro is None:
                total_fora_data += 1
                log(
                    f"[PULADO] {empresa} | NSU {nsu}: XML sem competência válida "
                    "para o filtro selecionado."
                )
                continue
            if not inicio <= data_filtro <= fim:
                if classe_documento == "EVENTO" and data_filtro > fim:
                    eventos_posteriores.setdefault(empresa, {})[str(nsu)] = registro_especial
                else:
                    total_fora_data += 1
                continue

            if classe_documento in {"EVENTO", "NAO_IDENTIFICADO"}:
                rotulo = "EVENTO" if classe_documento == "EVENTO" else "NAO_IDENTIFICADO"
                log(
                    f"[{rotulo}] {empresa} | NSU {nsu}: XML classificado como "
                    f"{rotulo.lower()} e aprovado pelo filtro de data."
                )
                filtrados.setdefault(empresa, {})[str(nsu)] = registro_especial
                continue

            documentos_comparacao = _documentos_de_nsu(conteudo_nsu, documentos_empresa)
            documentos_comparacao_txt = ", ".join(documentos_comparacao) if documentos_comparacao else documentos_empresa_txt

            tipo_xml, cnpj_prestador, cnpj_tomador, nome_prestador, nome_tomador, criterio_classificacao = _classificar_tipo_nota(root, documentos_comparacao)

            # XML relacionado aos documentos do certificado:
            #   PRESTADOR -> nota emitida
            #   TOMADOR   -> nota recebida
            #
            # XML não relacionado aos documentos do certificado:
            #   NAO_ENCONTRADO -> veio no lote retornado pela API, mas nenhum CPF/CNPJ
            #                    do certificado aparece como prestador nem tomador.
            #
            # Pedido atual: guardar também esses XMLs, desde que passem no filtro de data.
            # Para evitar confusão, eles entram como OUTROS_DO_LOTE e são salvos em
            # subpasta separada dentro da empresa selecionada.
            if tipo_xml == "NAO_ENCONTRADO":
                total_nao_pertence += 1

                if not SALVAR_XMLS_NAO_RELACIONADOS:
                    log(
                        f"[PULADO] {empresa} | NSU {nsu}: XML não pertence aos documentos do certificado {documentos_comparacao_txt}. "
                        f"Prestador={cnpj_prestador} - {nome_prestador}, Tomador={cnpj_tomador} - {nome_tomador}"
                    )
                    continue

                log(
                    f"[OUTROS_DO_LOTE] {empresa} | NSU {nsu}: passou no filtro de data, "
                    f"mas não pertence aos documentos do certificado {documentos_comparacao_txt}. "
                    f"Prestador={cnpj_prestador} - {nome_prestador}, Tomador={cnpj_tomador} - {nome_tomador}"
                )
                tipo_xml = "OUTROS_DO_LOTE"

            elif tipo_xml not in ("PRESTADOR", "TOMADOR"):
                total_erros_processamento += 1
                log(
                    f"[PULADO] {empresa} | NSU {nsu}: não foi possível classificar "
                    f"a nota ({criterio_classificacao})."
                )
                continue

            elif tipo_esperado and tipo_xml != tipo_esperado:
                total_fora_tipo += 1
                continue

            numero_nfse = _extrair_numero_nfse(root)

            filtrados.setdefault(empresa, {})[str(nsu)] = {
                "xml": xml_texto,
                "root": root,
                "data_geracao_api": data_geracao_txt,
                "data_documento": data_documento,
                "data_emissao": data_emissao,
                "competencia": competencia,
                "competencia_texto": competencia_texto,
                "tag_data_usada": tag_data,
                "texto_data_usada": texto_data,
                "tipo": tipo_xml,
                "documentos_consulta": documentos_comparacao,
                "cnpj_consulta": registros.get("CNPJ"),
                "cpf_consulta": registros.get("CPF"),
                "cnpj_prestador": cnpj_prestador,
                "cnpj_tomador": cnpj_tomador,
                "nome_prestador": nome_prestador,
                "nome_tomador": nome_tomador,
                "criterio_classificacao": criterio_classificacao,
                "numero_nfse": numero_nfse,
            }

    for empresa, eventos in eventos_posteriores.items():
        chaves_notas = {
            _extrair_chave_nfse(registro["root"])
            for registro in filtrados.get(empresa, {}).values()
            if registro.get("tipo") in {"PRESTADOR", "TOMADOR", "OUTROS_DO_LOTE"}
        }
        chaves_notas.discard("")
        for nsu, evento in eventos.items():
            chave_evento = _extrair_chave_nfse(evento["root"])
            if chave_evento and chave_evento in chaves_notas:
                filtrados.setdefault(empresa, {})[nsu] = evento
                log(
                    f"[EVENTO POSTERIOR] {empresa} | NSU {nsu}: evento vinculado "
                    "a uma nota aprovada pelo filtro."
                )
            else:
                total_fora_data += 1

    total_filtrados = sum(len(registros) for registros in filtrados.values())
    log(
        "Resumo dos filtros: "
        f"lidos={total_lidos}, aprovados={total_filtrados}, "
        f"fora_data={total_fora_data}, fora_tipo={total_fora_tipo}, "
        f"outros_do_lote={total_nao_pertence}, erros_processamento={total_erros_processamento}"
    )

    resumo = {
        "lidos": total_lidos,
        "aprovados": total_filtrados,
        "fora_data": total_fora_data,
        "fora_tipo": total_fora_tipo,
        "outros_do_lote": total_nao_pertence,
        "erros_processamento": total_erros_processamento,
    }
    return (filtrados, resumo) if retornar_resumo else filtrados


def _nome_seguro(nome: str, limite: int = 100) -> str:
    nome = re.sub(r'[<>:"/\\|?*]', "_", str(nome))
    nome = re.sub(r"\s+", " ", nome).strip()
    return nome[:limite] or "SEM_NOME"


def _gerar_pdf_danfse(xml_texto: str, caminho_pdf: Path) -> None:
    """Gera PDF e garante que o arquivo exista no final."""

    from brazilfiscalreport.danfse import Danfse

    caminho_pdf.parent.mkdir(parents=True, exist_ok=True)

    erros: list[str] = []

    def tentar(instancia: Any) -> None:
        retorno = instancia.output(str(caminho_pdf))
        if isinstance(retorno, (bytes, bytearray)) and not caminho_pdf.exists():
            caminho_pdf.write_bytes(bytes(retorno))
        elif isinstance(retorno, str) and retorno.startswith("%PDF") and not caminho_pdf.exists():
            caminho_pdf.write_bytes(retorno.encode("latin-1", errors="ignore"))

    # Tentativa 1: XML em texto direto, como o projeto já usava.
    try:
        tentar(Danfse(xml_texto))
    except Exception as erro:
        erros.append(f"XML direto: {erro}")

    # Tentativa 2: alguns geradores aceitam melhor o caminho de um XML temporário.
    if not caminho_pdf.exists() or caminho_pdf.stat().st_size == 0:
        try:
            with tempfile.NamedTemporaryFile("w", suffix=".xml", encoding="utf-8", delete=False) as tmp:
                tmp.write(xml_texto)
                tmp_path = Path(tmp.name)
            try:
                tentar(Danfse(str(tmp_path)))
            finally:
                tmp_path.unlink(missing_ok=True)
        except Exception as erro:
            erros.append(f"XML temporário: {erro}")

    if not caminho_pdf.exists() or caminho_pdf.stat().st_size == 0:
        detalhe = " | ".join(erros) if erros else "sem exceção, mas arquivo não foi criado"
        raise RuntimeError(f"Danfse não gerou PDF válido: {detalhe}")


def _salvar_arquivos(
    xmls_filtrados: dict[str, dict[str, Any]],
    diretorio: str,
    gerar_xml: bool,
    gerar_pdf: bool,
    gerar_relatorio: bool,
    data_de: str,
    data_ate: str,
    tipo_nota: str,
    log: LogFunc,
) -> dict[str, int]:
    pasta_base = Path(diretorio)
    pasta_base.mkdir(parents=True, exist_ok=True)

    resumo = {
        "xmls_gerados": 0,
        "pdfs_gerados": 0,
        "relatorios_gerados": 0,
        "erros": 0,
    }

    for empresa, registros in xmls_filtrados.items():
        pasta_empresa = pasta_base / _nome_seguro(empresa)
        pasta_empresa.mkdir(parents=True, exist_ok=True)
        log(f"Salvando arquivos em: {pasta_empresa}")

        arquivos_zip: dict[str, zipfile.ZipFile] = {}
        caminhos_zip: dict[str, Path] = {}
        zips_com_falha: set[str] = set()
        timestamp_zip = _timestamp_utc_menos_3()

        if gerar_xml or gerar_pdf:
            try:
                for nsu, registro in registros.items():
                    xml_texto = registro["xml"]
                    data_documento = registro.get("data_documento") or registro.get("data_emissao")
                    data_txt = data_documento.strftime("%Y%m%d")
                    numero = _nome_seguro(
                        registro.get("numero_nfse") or "SEM_NUMERO",
                        limite=40,
                    )

                    tipo_xml = registro.get("tipo") or "SEM_TIPO"
                    subpasta_por_tipo = {
                        "PRESTADOR": "Emitidas",
                        "TOMADOR": "Recebidas",
                        "OUTROS_DO_LOTE": "Outros_do_lote",
                        "EVENTO": "Eventos",
                        "NAO_IDENTIFICADO": "Nao_identificados",
                    }
                    subpasta = subpasta_por_tipo.get(tipo_xml, _nome_seguro(tipo_xml))
                    tipo_nome = _nome_seguro(tipo_xml, limite=30)
                    nome_base = (
                        f"{data_txt}_{tipo_nome}_NFSe_{numero}_"
                        f"NSU_{_nome_seguro(nsu, limite=40)}"
                    )

                    if gerar_xml and subpasta not in arquivos_zip and subpasta not in zips_com_falha:
                        try:
                            caminho_zip = pasta_empresa / f"XMLs_{subpasta}_{timestamp_zip}.zip"
                            caminhos_zip[subpasta] = caminho_zip
                            arquivos_zip[subpasta] = zipfile.ZipFile(
                                caminho_zip, "x", compression=zipfile.ZIP_DEFLATED
                            )
                        except Exception as erro:
                            zips_com_falha.add(subpasta)
                            resumo["erros"] += 1
                            log(
                                f"[ERRO] Falha ao criar ZIP {subpasta} de {empresa}: {erro}"
                            )

                    arquivo_zip = arquivos_zip.get(subpasta)
                    if arquivo_zip is not None:
                        try:
                            arquivo_zip.writestr(f"{nome_base}.xml", xml_texto.encode("utf-8"))
                            resumo["xmls_gerados"] += 1
                        except Exception as erro:
                            resumo["erros"] += 1
                            log(
                                f"[ERRO] Falha ao adicionar XML ao ZIP {empresa} | "
                                f"NSU {nsu}: {erro}"
                            )

                    if gerar_pdf and tipo_xml in {"PRESTADOR", "TOMADOR", "OUTROS_DO_LOTE"}:
                        pasta_saida = pasta_empresa / subpasta
                        pasta_saida.mkdir(parents=True, exist_ok=True)
                        try:
                            caminho_pdf = pasta_saida / f"{nome_base}.pdf"
                            _gerar_pdf_danfse(xml_texto, caminho_pdf)
                            resumo["pdfs_gerados"] += 1
                        except Exception as erro:
                            resumo["erros"] += 1
                            log(
                                f"[ERRO] Falha ao gerar PDF {empresa} | "
                                f"NSU {nsu}: {erro}"
                            )
                    elif gerar_pdf:
                        log(
                            f"[AVISO] {empresa} | NSU {nsu}: PDF não gerado para "
                            f"documento do tipo {tipo_xml}."
                        )
            finally:
                for subpasta, arquivo_zip in arquivos_zip.items():
                    arquivo_zip.close()
                    log(f"XMLs compactados em: {caminhos_zip[subpasta]}")

        if gerar_relatorio:
            try:
                inicio = _parse_data_br(data_de).strftime("%Y%m%d")
                fim = _parse_data_br(data_ate).strftime("%Y%m%d")
                tipo_nome = _nome_seguro(tipo_nota, limite=30)
                caminho_relatorio = pasta_empresa / (
                    f"Relatorio_NFSe_{tipo_nome}_{inicio}_a_{fim}.xlsx"
                )
                gerar_relatorio_excel(registros, caminho_relatorio)
                resumo["relatorios_gerados"] += 1
                log(
                    f"Relatório Excel gerado para {empresa}: "
                    f"{caminho_relatorio.name} ({len(registros)} nota(s))."
                )
            except Exception as erro:
                resumo["erros"] += 1
                log(f"[ERRO] Falha ao gerar relatório Excel de {empresa}: {erro}")

    return resumo
