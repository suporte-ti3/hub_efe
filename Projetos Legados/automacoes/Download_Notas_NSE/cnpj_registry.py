"""Cadastro compartilhado e concorrente de CNPJs para consulta por procuração."""

from __future__ import annotations

import getpass
import msvcrt
import os
import re
import shutil
import tempfile
import time
import unicodedata
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill


REGISTRY_PATH_VARIABLE = "CNPJ_REGISTRY_PATH"
DEFAULT_REGISTRY_PATH = Path(
    r"Z:\Comum\TI\Apps Instalação\Download_NSE_ADN\Cadastro_CNPJs_NFSe.xlsx"
)
SHEET_NAME = "Empresas"
HEADERS = (
    "NOME DA EMPRESA",
    "CNPJ CONSULTA",
    "PASTA",
    "ORIGEM",
    "ATUALIZADO POR",
    "ATUALIZADO EM",
)
LOCK_TIMEOUT_SECONDS = 10.0
MAX_BACKUPS = 30


class CadastroCnpjOcupadoError(RuntimeError):
    """Outro usuário está gravando o cadastro compartilhado."""


def caminho_cadastro_cnpjs() -> Path:
    configurado = str(os.getenv(REGISTRY_PATH_VARIABLE) or "").strip()
    return Path(configurado).expanduser().resolve() if configurado else DEFAULT_REGISTRY_PATH


def _caminho_legado_local() -> Path | None:
    local_app_data = os.getenv("LOCALAPPDATA")
    if not local_app_data or os.getenv(REGISTRY_PATH_VARIABLE):
        return None
    return Path(local_app_data) / "Downloader" / "Cadastro_CNPJs_NFSe.xlsx"


def _somente_digitos(valor: Any) -> str:
    return re.sub(r"\D", "", str(valor or ""))


def _cnpj_valido(valor: Any) -> str | None:
    digitos = _somente_digitos(valor)
    return digitos if len(digitos) == 14 else None


def _cnpj_de_planilha(valor: Any) -> str | None:
    """Aceita CNPJ textual ou numérico que perdeu um zero inicial no Excel."""

    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        digitos = str(int(valor))
        if len(digitos) == 13:
            digitos = digitos.zfill(14)
        return digitos if len(digitos) == 14 else None
    return _cnpj_valido(valor)


def _agora() -> str:
    return datetime.now().strftime("%d/%m/%Y %H:%M:%S")


def _data_brasileira(valor: Any) -> tuple[str, bool]:
    texto = str(valor or "").strip()
    if not texto:
        return "", False
    try:
        data = datetime.fromisoformat(texto)
    except ValueError:
        return texto, False
    return data.strftime("%d/%m/%Y %H:%M:%S"), True


def _usuario_atual() -> str:
    return getpass.getuser() or os.getenv("USERNAME") or "Usuário desconhecido"


@contextmanager
def _bloqueio_exclusivo(caminho: Path) -> Iterator[None]:
    """Obtém um byte-range lock do Windows, inclusive através de SMB."""

    caminho.parent.mkdir(parents=True, exist_ok=True)
    lock_path = caminho.with_suffix(caminho.suffix + ".lock")
    arquivo = open(lock_path, "a+b")
    try:
        arquivo.seek(0, os.SEEK_END)
        if arquivo.tell() == 0:
            arquivo.write(b"0")
            arquivo.flush()
        limite = time.monotonic() + LOCK_TIMEOUT_SECONDS
        while True:
            try:
                arquivo.seek(0)
                msvcrt.locking(arquivo.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError as erro:
                if time.monotonic() >= limite:
                    raise CadastroCnpjOcupadoError(
                        "O cadastro de CNPJs está sendo atualizado por outro usuário. "
                        "Aguarde alguns segundos e tente novamente."
                    ) from erro
                time.sleep(0.15)
        try:
            yield
        finally:
            arquivo.seek(0)
            msvcrt.locking(arquivo.fileno(), msvcrt.LK_UNLCK, 1)
    finally:
        arquivo.close()


def _registro_vazio(nome: str) -> dict[str, str]:
    return {"nome": nome, "cnpj": "", "pasta": "", "origem": "", "atualizado_por": "", "atualizado_em": ""}


def _ler_registros(
    caminho: Path, *, rastrear_conversao_data: bool = False
) -> list[dict[str, str]]:
    if not caminho.is_file():
        return []
    workbook = load_workbook(caminho, read_only=True, data_only=True)
    try:
        planilha = workbook[SHEET_NAME] if SHEET_NAME in workbook.sheetnames else workbook.active
        registros: list[dict[str, str]] = []
        cabecalhos = [str(celula.value or "").strip().upper() for celula in planilha[1]]
        indices = {cabecalho: indice for indice, cabecalho in enumerate(cabecalhos)}
        # Compatibilidade com a versão anterior, que ainda não possuía PASTA.
        def valor(valores: tuple[Any, ...], cabecalho: str) -> Any:
            indice = indices.get(cabecalho)
            return valores[indice] if indice is not None and indice < len(valores) else None

        for valores_originais in planilha.iter_rows(min_row=2, values_only=True):
            valores = tuple(valores_originais)
            nome = str(valor(valores, "NOME DA EMPRESA") or "").strip()
            if nome:
                data_formatada, data_convertida = _data_brasileira(valor(valores, "ATUALIZADO EM"))
                registro = {
                        "nome": nome,
                        "cnpj": str(valor(valores, "CNPJ CONSULTA") or "").strip(),
                        "pasta": str(valor(valores, "PASTA") or "").strip(),
                        "origem": str(valor(valores, "ORIGEM") or "").strip(),
                        "atualizado_por": str(valor(valores, "ATUALIZADO POR") or "").strip(),
                        "atualizado_em": data_formatada,
                }
                if rastrear_conversao_data and data_convertida:
                    registro["_data_convertida"] = "1"
                registros.append(registro)
        return registros
    finally:
        workbook.close()


def listar_cadastro_cnpjs() -> list[dict[str, str]]:
    return _ler_registros(caminho_cadastro_cnpjs())


def _normalizar_texto(valor: Any) -> str:
    texto = unicodedata.normalize("NFD", str(valor or "").upper().strip())
    texto = "".join(c for c in texto if unicodedata.category(c) != "Mn")
    return re.sub(r"[^A-Z0-9]", "", texto)


def empresas_por_planilha(
    caminho_planilha: str | Path,
    empresas_disponiveis: list[str],
) -> tuple[list[str], list[str]]:
    """Relaciona a coluna CNPJ de uma planilha às empresas da interface."""

    workbook = load_workbook(Path(caminho_planilha), read_only=True, data_only=True)
    try:
        planilha = workbook.active
        cabecalhos = [_normalizar_texto(celula.value) for celula in planilha[1]]
        if "CNPJ" not in cabecalhos:
            raise ValueError('A planilha selecionada não possui uma coluna chamada "CNPJ".')
        indice_cnpj = cabecalhos.index("CNPJ")
        solicitados = {
            cnpj
            for valores in planilha.iter_rows(min_row=2, values_only=True)
            if indice_cnpj < len(valores) and (cnpj := _cnpj_de_planilha(valores[indice_cnpj]))
        }
    finally:
        workbook.close()

    cadastro = {registro["nome"]: _cnpj_valido(registro["cnpj"]) for registro in listar_cadastro_cnpjs()}
    encontradas = [
        empresa
        for empresa in empresas_disponiveis
        if cadastro.get(empresa) in solicitados
    ]
    encontrados_cnpj = {cadastro[empresa] for empresa in encontradas}
    return encontradas, sorted(solicitados - encontrados_cnpj)


def _criar_backup(caminho: Path) -> None:
    if not caminho.is_file():
        return
    pasta = caminho.parent / "backups_cnpj"
    pasta.mkdir(parents=True, exist_ok=True)
    instante = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    shutil.copy2(caminho, pasta / f"Cadastro_CNPJs_NFSe_{instante}.xlsx")
    backups = sorted(pasta.glob("Cadastro_CNPJs_NFSe_*.xlsx"), key=lambda p: p.stat().st_mtime)
    for antigo in backups[:-MAX_BACKUPS]:
        antigo.unlink(missing_ok=True)


def _salvar_registros(caminho: Path, registros: list[dict[str, str]]) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    workbook = Workbook()
    planilha = workbook.active
    planilha.title = SHEET_NAME
    planilha.append(HEADERS)
    for registro in registros:
        planilha.append(tuple(registro[chave] for chave in ("nome", "cnpj", "pasta", "origem", "atualizado_por", "atualizado_em")))
    for celula in planilha[1]:
        celula.fill = PatternFill("solid", fgColor="7F1D1D")
        celula.font = Font(color="FFFFFF", bold=True)
    for coluna, largura in {"A": 72, "B": 22, "C": 34, "D": 18, "E": 24, "F": 25}.items():
        planilha.column_dimensions[coluna].width = largura
    planilha.freeze_panes = "A2"
    planilha.auto_filter.ref = planilha.dimensions
    for celula in planilha["B"][1:]:
        celula.number_format = "@"

    temporario: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(prefix=f".{caminho.stem}_", suffix=".xlsx", dir=caminho.parent, delete=False) as arquivo:
            temporario = Path(arquivo.name)
        workbook.save(temporario)
        workbook.close()
        _criar_backup(caminho)
        os.replace(temporario, caminho)
        temporario = None
    finally:
        workbook.close()
        if temporario is not None:
            temporario.unlink(missing_ok=True)


def sincronizar_cadastro_cnpjs(registros_empresas: dict[str, dict[str, Any]]) -> tuple[Path, dict[str, str]]:
    """Inclui empresas e CNPJs de certificados sem perder alterações concorrentes."""

    caminho = caminho_cadastro_cnpjs()
    with _bloqueio_exclusivo(caminho):
        atuais = _ler_registros(caminho, rastrear_conversao_data=True)
        if not atuais and (legado := _caminho_legado_local()) and legado != caminho:
            atuais = _ler_registros(legado)
            for registro_legado in atuais:
                if registro_legado["cnpj"] and not registro_legado["origem"]:
                    registro_legado.update(
                        origem="Importado",
                        atualizado_por=_usuario_atual(),
                        atualizado_em=_agora(),
                    )
        por_nome = {registro["nome"]: registro for registro in atuais}
        ordem_antiga = [registro["nome"] for registro in atuais]
        alterado = any(registro.pop("_data_convertida", "") for registro in atuais)
        for nome, dados_empresa in registros_empresas.items():
            if nome not in por_nome:
                por_nome[nome] = _registro_vazio(nome)
                alterado = True
            registro = por_nome[nome]
            cnpj_certificado = _cnpj_valido(dados_empresa.get("CnpjConsulta"))
            if cnpj_certificado and (
                _cnpj_valido(registro["cnpj"]) != cnpj_certificado
                or registro["origem"] in {"", "Importado"}
            ):
                registro.update(cnpj=cnpj_certificado, origem="Certificado", atualizado_por=_usuario_atual(), atualizado_em=_agora())
                alterado = True
        nomes_atuais = sorted(registros_empresas, key=str.casefold)
        nomes_antigos = [nome for nome in ordem_antiga if nome not in registros_empresas]
        ordenados = [por_nome[nome] for nome in nomes_atuais + nomes_antigos]
        if [registro["nome"] for registro in ordenados] != ordem_antiga:
            alterado = True
        if alterado or not caminho.exists():
            _salvar_registros(caminho, ordenados)
        preenchidos = {
            registro["nome"]: cnpj
            for registro in ordenados
            if (cnpj := _cnpj_valido(registro["cnpj"])) is not None
        }
        return caminho, preenchidos


def salvar_cnpj_empresa(
    nome_empresa: str, cnpj: str, pasta: str | None = None
) -> dict[str, str]:
    """Atualiza os dados de uma empresa após reler a versão mais recente."""

    nome_empresa = str(nome_empresa or "").strip()
    if not nome_empresa:
        raise ValueError("Selecione uma empresa.")
    cnpj_formatado = _somente_digitos(cnpj)
    if cnpj_formatado and len(cnpj_formatado) != 14:
        raise ValueError("O CNPJ deve possuir 14 dígitos.")
    caminho = caminho_cadastro_cnpjs()
    with _bloqueio_exclusivo(caminho):
        registros = _ler_registros(caminho)
        por_nome = {registro["nome"]: registro for registro in registros}
        registro = por_nome.setdefault(nome_empresa, _registro_vazio(nome_empresa))
        cnpj_alterado = registro["cnpj"] != cnpj_formatado
        registro["cnpj"] = cnpj_formatado
        if pasta is None or cnpj_alterado:
            registro["origem"] = "Manual" if cnpj_formatado else ""
        if pasta is not None:
            registro["pasta"] = str(pasta).strip()
        registro.update(atualizado_por=_usuario_atual(), atualizado_em=_agora())
        _salvar_registros(caminho, sorted(por_nome.values(), key=lambda item: item["nome"].casefold()))
        return dict(registro)
