from __future__ import annotations

import copy
import math
import sys
import threading
import traceback
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd
import webview

from src.export.excel import exportar_excel_v1
from src.pipeline.fechamento import executar_fechamento


PROGRESSO_ETAPAS = {
    "inicio": (2, "Preparando execução"),
    "consultando_clientes": (6, "Consultando clientes na Omie"),
    "clientes": (14, "Validando códigos e documentos dos clientes"),
    "consultando_categorias": (18, "Consultando categorias na Omie"),
    "categorias": (25, "Organizando categorias"),
    "consultando_contas_correntes": (29, "Consultando contas correntes na Omie"),
    "contas_correntes": (35, "Organizando contas correntes"),
    "carregando_plano_contas": (39, "Carregando plano de contas do template"),
    "consultando_recebimentos": (44, "Consultando recebimentos na Omie"),
    "recebimentos": (55, "Preparando recebimentos"),
    "boletos": (61, "Montando boletos"),
    "consultando_pagamentos": (64, "Consultando pagamentos na Omie"),
    "pagamentos": (73, "Preparando pagamentos"),
    "montando_pagamentos_detalhados": (77, "Montando pagamentos detalhados"),
    "movimentos": (84, "Consolidando movimentos financeiros"),
    "consultando_faturamento": (87, "Consultando faturamento na Omie"),
    "faturamento": (93, "Preparando faturamento"),
    "excel_tabelas": (96, "Atualizando tabelas do Excel"),
    "excel_pivots": (98, "Atualizando tabelas dinâmicas"),
    "excel_salvando": (99, "Salvando relatório Excel"),
}


def _valor_json(valor: Any) -> Any:
    if valor is None or valor is pd.NA:
        return ""
    try:
        if pd.isna(valor):
            return ""
    except (TypeError, ValueError):
        pass
    if isinstance(valor, (pd.Timestamp, datetime, date)):
        return valor.strftime("%d/%m/%Y")
    if isinstance(valor, float):
        return valor if math.isfinite(valor) else ""
    if hasattr(valor, "item"):
        try:
            return valor.item()
        except Exception:
            pass
    return str(valor)


def _preparar_preview(dataframe: pd.DataFrame) -> dict[str, list[Any]]:
    preferidas = [
        "dDtPagamento", "Data", "Data de Pagamento", "cNumTitulo", "Núm. NF",
        "Razão Social", "Razão Social/Nome", "nCodCliente", "cCodCateg",
        "Valor", "Valor (R$)", "Valor NF (R$)", "Valor em Aberto (R$)",
        "cStatus", "Situação",
    ]
    colunas = [coluna for coluna in preferidas if coluna in dataframe.columns][:7]
    if not colunas:
        colunas = list(dataframe.columns[:7])
    amostra = dataframe[colunas].head(100)
    return {
        "head": [str(coluna) for coluna in colunas],
        "rows": [[_valor_json(valor) for valor in linha] for linha in amostra.itertuples(index=False, name=None)],
    }


class DashboardApi:
    def __init__(self, project_root: Path):
        self.project_root = project_root
        self.template = project_root / "data" / "relatorio_fechamento_V1.xlsx"
        self._window: webview.Window | None = None
        self._lock = threading.Lock()
        self._executando = False
        self._versao = 0
        self._estado = self._estado_inicial()

    @staticmethod
    def _estado_inicial() -> dict[str, Any]:
        return {
            "status": "pronto",
            "mensagem": "Pronto para executar",
            "percentual": 0,
            "metricas": {chave: None for chave in (
                "clientes", "categorias", "contas_correntes", "recebimentos",
                "pagamentos", "movimentos", "saldo",
            )},
            "datasets": {chave: {"head": [], "rows": []} for chave in (
                "recebimentos", "pagamentos", "faturamento", "boletos",
            )},
            "arquivo": None,
            "erro": None,
            "detalhes": None,
        }

    def _alterar(self, **campos: Any) -> None:
        with self._lock:
            self._estado.update(campos)
            self._versao += 1

    def obter_estado(self) -> dict[str, Any]:
        with self._lock:
            estado = copy.deepcopy(self._estado)
            estado["versao"] = self._versao
            estado["executando"] = self._executando
            return estado

    def configuracao_inicial(self) -> dict[str, str]:
        if getattr(sys, "frozen", False):
            pasta = Path(sys.executable).resolve().parent.parent / "output"
        else:
            pasta = self.project_root / "output"
        pasta.mkdir(parents=True, exist_ok=True)
        return {"diretorio_saida": str(pasta.resolve())}

    def selecionar_diretorio(self, diretorio_atual: str = "") -> str | None:
        if self._window is None:
            return None
        selecionado = self._window.create_file_dialog(
            webview.FOLDER_DIALOG,
            directory=diretorio_atual or str(self.project_root),
        )
        return selecionado[0] if selecionado else None

    def executar(self, parametros: dict[str, str]) -> dict[str, Any]:
        with self._lock:
            if self._executando:
                return {"ok": False, "erro": "Já existe um fechamento em execução."}
            self._executando = True
            self._estado = self._estado_inicial()
            self._estado.update(status="executando", mensagem="Preparando execução")
            self._versao += 1

        try:
            data_inicial = date.fromisoformat(parametros["data_inicial"])
            data_final = date.fromisoformat(parametros["data_final"])
            if data_final < data_inicial:
                raise ValueError("A data final não pode ser anterior à data inicial.")
            if not self.template.is_file():
                raise FileNotFoundError(f"Template V1 não encontrado: {self.template}")

            diretorio = Path(parametros["diretorio_saida"]).expanduser().resolve()
            if not diretorio.is_dir():
                raise NotADirectoryError(f"Diretório de saída não encontrado: {diretorio}")
            saida = diretorio / f"fechamento_{data_inicial:%Y_%m}.xlsx"

            resultado = executar_fechamento(
                data_inicial=data_inicial,
                data_final=data_final,
                caminho_v1=self.template,
                callback_progresso=self._progresso,
            )
            self._alterar(percentual=95, mensagem="Preparando template Excel V1")
            arquivo = exportar_excel_v1(
                resultado=resultado,
                caminho_template_v1=self.template,
                caminho_saida=saida,
                data_inicial=data_inicial,
                callback_progresso=lambda etapa: self._progresso(etapa, {}),
            )
            self._alterar(
                status="concluido",
                percentual=100,
                mensagem="Relatório Excel gerado com sucesso",
                arquivo=str(arquivo.resolve()),
            )
            return {"ok": True, "arquivo": str(arquivo.resolve())}
        except Exception as exc:
            detalhes = traceback.format_exc()
            with self._lock:
                # Descarta todos os números e dados parciais da execução.
                self._estado = self._estado_inicial()
                self._estado.update(
                    status="erro",
                    mensagem=str(exc),
                    percentual=0,
                    erro=str(exc),
                    detalhes=detalhes,
                )
                self._versao += 1
            return {"ok": False, "erro": str(exc)}
        finally:
            with self._lock:
                self._executando = False
                self._versao += 1

    def _progresso(self, etapa: str, dados: dict[str, Any]) -> None:
        percentual, mensagem = PROGRESSO_ETAPAS.get(etapa, (0, etapa))
        with self._lock:
            self._estado["percentual"] = max(self._estado["percentual"], percentual)
            self._estado["mensagem"] = mensagem
            if "quantidade" in dados and etapa in self._estado["metricas"]:
                self._estado["metricas"][etapa] = dados["quantidade"]
            if etapa == "movimentos":
                self._estado["metricas"]["saldo"] = dados.get("saldo", 0)
            if etapa in self._estado["datasets"] and isinstance(dados.get("dataframe"), pd.DataFrame):
                self._estado["datasets"][etapa] = _preparar_preview(dados["dataframe"])
            self._versao += 1

    def abrir_pasta_saida(self, pasta: str) -> bool:
        import os

        destino = Path(pasta).expanduser().resolve()
        if not destino.is_dir():
            raise NotADirectoryError(f"Diretório não encontrado: {destino}")
        os.startfile(destino)
        return True


def _recursos_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "src" / "ui" / "web"
    return Path(__file__).resolve().parent / "web"


def _tamanho_janela() -> tuple[int, int]:
    """Calcula 80% do monitor principal para a janela desktop."""
    try:
        import ctypes

        usuario32 = ctypes.windll.user32
        usuario32.SetProcessDPIAware()
        return (
            max(760, int(usuario32.GetSystemMetrics(0) * 0.8)),
            max(560, int(usuario32.GetSystemMetrics(1) * 0.8)),
        )
    except Exception:
        return 1280, 720


def executar_interface(project_root: Path) -> None:
    api = DashboardApi(project_root.resolve())
    largura, altura = _tamanho_janela()
    api._window = webview.create_window(
        "Relatório BPO",
        (_recursos_dir() / "index.html").as_uri(),
        js_api=api,
        width=largura,
        height=altura,
        min_size=(760, 560),
        background_color="#dddddd",
    )
    webview.start(debug=False)
