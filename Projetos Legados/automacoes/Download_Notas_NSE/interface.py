"""Interface gráfica moderna para consulta e download de NFS-e."""

from __future__ import annotations

import datetime as dt
import calendar
import queue
import threading
from typing import Any

import customtkinter as ctk
from tkcalendar import DateEntry
from tkinter import filedialog, messagebox, ttk

from backend import (
    executar_prestadas_dominio_backend,
    executar_robo_backend,
    get_empresas_ui,
)
from cnpj_registry import (
    empresas_por_planilha,
    listar_cadastro_cnpjs,
    salvar_cnpj_empresa,
)


CORES = {
    "fundo": "#090B10",
    "card": "#14171F",
    "superficie": "#1B1F29",
    "superficie_hover": "#252A36",
    "borda": "#2A2F3A",
    "vermelho": "#DC2626",
    "vermelho_hover": "#B91C1C",
    "vermelho_escuro": "#7F1D1D",
    "vermelho_suave": "#3B1619",
    "texto": "#F8FAFC",
    "texto_secundario": "#9CA3AF",
    "sucesso": "#22C55E",
    "alerta": "#F59E0B",
    "erro": "#EF4444",
}


class DownloadNFSeApp(ctk.CTk):
    """Janela principal do aplicativo."""

    def __init__(self) -> None:
        super().__init__()

        self.title("Download NFSe")
        largura_tela = self.winfo_screenwidth()
        altura_tela = self.winfo_screenheight()
        largura = min(1180, max(920, largura_tela - 48))
        altura = min(820, max(660, altura_tela - 72))
        posicao_x = max(0, (largura_tela - largura) // 2)
        posicao_y = max(0, (altura_tela - altura) // 2)
        self.geometry(f"{largura}x{altura}+{posicao_x}+{posicao_y}")
        self.minsize(min(1020, largura), min(700, altura))
        self.configure(fg_color=CORES["fundo"])

        self.empresas: list[str] = []
        self.empresas_vars: dict[str, ctk.BooleanVar] = {}
        self.ordem_atual = "az"
        self.diretorio_selecionado = ""

        self.log_buffer: list[str] = []
        self.janela_logs: ctk.CTkToplevel | None = None
        self.janela_cnpjs: ctk.CTkToplevel | None = None
        self.caixa_log_completa: ctk.CTkTextbox | None = None

        self._eventos_ui: queue.Queue[tuple[str, Any]] = queue.Queue()
        self._fechando = False
        self._execucao_ativa = False
        self._carregando_empresas = False
        self._debounce_busca: str | None = None

        self._configurar_fontes()
        self._configurar_estilo_calendario()
        self.montar_tela()
        self.protocol("WM_DELETE_WINDOW", self._ao_fechar)

        self.after(80, self._processar_eventos_ui)
        self.after(350, self.carregar_empresas_em_thread)

    # ============================================================
    # TEMA E ESTRUTURA
    # ============================================================

    def _configurar_fontes(self) -> None:
        self.fonte_titulo = ctk.CTkFont("Segoe UI", 28, "bold")
        self.fonte_subtitulo = ctk.CTkFont("Segoe UI", 13)
        self.fonte_card = ctk.CTkFont("Segoe UI", 17, "bold")
        self.fonte_label = ctk.CTkFont("Segoe UI", 13, "bold")
        self.fonte_texto = ctk.CTkFont("Segoe UI", 13)
        self.fonte_pequena = ctk.CTkFont("Segoe UI", 11)
        self.fonte_botao = ctk.CTkFont("Segoe UI", 14, "bold")

    def _configurar_estilo_calendario(self) -> None:
        estilo = ttk.Style(self)
        try:
            estilo.theme_use("clam")
        except Exception:
            pass

        estilo.configure(
            "NFSe.DateEntry",
            fieldbackground=CORES["superficie"],
            background=CORES["vermelho"],
            foreground=CORES["texto"],
            arrowcolor=CORES["texto"],
            bordercolor=CORES["borda"],
            lightcolor=CORES["borda"],
            darkcolor=CORES["borda"],
            padding=7,
        )
        estilo.map(
            "NFSe.DateEntry",
            fieldbackground=[("readonly", CORES["superficie"])],
            foreground=[("readonly", CORES["texto"])],
            selectbackground=[("readonly", CORES["vermelho_escuro"])],
            selectforeground=[("readonly", CORES["texto"])],
        )

    def montar_tela(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self._criar_cabecalho()
        self._criar_conteudo_principal()
        self._criar_barra_acao()
        self.criar_area_log()

    def _criar_cabecalho(self) -> None:
        cabecalho = ctk.CTkFrame(
            self,
            height=88,
            corner_radius=0,
            fg_color=CORES["card"],
            border_width=0,
        )
        cabecalho.grid(row=0, column=0, sticky="ew")
        cabecalho.grid_propagate(False)
        cabecalho.grid_columnconfigure(1, weight=1)

        marca = ctk.CTkFrame(
            cabecalho,
            width=50,
            height=50,
            corner_radius=15,
            fg_color=CORES["vermelho"],
        )
        marca.grid(row=0, column=0, rowspan=2, padx=(28, 16), pady=19)
        marca.grid_propagate(False)
        ctk.CTkLabel(
            marca,
            text="NF",
            font=ctk.CTkFont("Segoe UI", 16, "bold"),
            text_color="#FFFFFF",
        ).place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(
            cabecalho,
            text="Download NFSe",
            font=self.fonte_titulo,
            text_color=CORES["texto"],
        ).grid(row=0, column=1, sticky="sw", pady=(15, 0))
        ctk.CTkLabel(
            cabecalho,
            text="Consulte, organize e exporte documentos fiscais em um só lugar",
            font=self.fonte_subtitulo,
            text_color=CORES["texto_secundario"],
        ).grid(row=1, column=1, sticky="nw", pady=(0, 15))

        self.status_frame = ctk.CTkFrame(
            cabecalho,
            fg_color=CORES["superficie"],
            corner_radius=18,
            border_width=1,
            border_color=CORES["borda"],
        )
        self.status_frame.grid(row=0, column=2, rowspan=2, padx=28, pady=24)

        self.status_label = ctk.CTkLabel(
            self.status_frame,
            text="●  Preparando",
            font=self.fonte_pequena,
            text_color=CORES["alerta"],
        )
        self.status_label.pack(padx=15, pady=8)

    def _criar_conteudo_principal(self) -> None:
        self.conteudo = ctk.CTkFrame(self, fg_color="transparent")
        self.conteudo.grid(row=1, column=0, padx=24, pady=20, sticky="nsew")
        self.conteudo.grid_columnconfigure(0, weight=11, uniform="coluna")
        self.conteudo.grid_columnconfigure(1, weight=9, uniform="coluna")
        self.conteudo.grid_rowconfigure(0, weight=1)

        self.painel_empresas = ctk.CTkScrollableFrame(
            self.conteudo,
            fg_color="transparent",
            corner_radius=0,
            scrollbar_button_color=CORES["vermelho_escuro"],
            scrollbar_button_hover_color=CORES["vermelho"],
        )
        self.painel_empresas.grid(
            row=0,
            column=0,
            padx=(0, 10),
            sticky="nsew",
        )
        self.painel_empresas.grid_columnconfigure(0, weight=1)
        self.criar_area_empresas()

        self.painel_configuracao = ctk.CTkScrollableFrame(
            self.conteudo,
            fg_color="transparent",
            corner_radius=0,
            scrollbar_button_color=CORES["vermelho_escuro"],
            scrollbar_button_hover_color=CORES["vermelho"],
        )
        self.painel_configuracao.grid(
            row=0,
            column=1,
            padx=(10, 0),
            sticky="nsew",
        )
        self.painel_configuracao.grid_columnconfigure(0, weight=1)

        self.criar_area_periodo()
        self.criar_area_arquivos()
        self.criar_area_diretorio()

    def _novo_card(
        self,
        parent: ctk.CTkBaseClass,
        titulo: str,
        descricao: str,
    ) -> ctk.CTkFrame:
        card = ctk.CTkFrame(
            parent,
            fg_color=CORES["card"],
            corner_radius=16,
            border_width=1,
            border_color=CORES["borda"],
        )
        card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            card,
            text=titulo,
            font=self.fonte_card,
            text_color=CORES["texto"],
        ).grid(row=0, column=0, padx=20, pady=(17, 2), sticky="w")
        ctk.CTkLabel(
            card,
            text=descricao,
            font=self.fonte_pequena,
            text_color=CORES["texto_secundario"],
            justify="left",
        ).grid(row=1, column=0, padx=20, pady=(0, 14), sticky="w")
        return card

    # ============================================================
    # EMPRESAS
    # ============================================================

    def criar_area_empresas(self) -> None:
        self.card_empresas = self._novo_card(
            self.painel_empresas,
            "Empresas",
            "Selecione uma ou mais empresas para consultar no ADN.",
        )
        self.card_empresas.grid(row=0, column=0, sticky="ew")

        self.label_contador_empresas = ctk.CTkLabel(
            self.card_empresas,
            text="0 de 0 selecionadas",
            font=self.fonte_pequena,
            text_color=CORES["vermelho"],
        )
        self.label_contador_empresas.grid(
            row=0,
            column=1,
            padx=20,
            pady=(17, 2),
            sticky="e",
        )

        frame_pesquisa = ctk.CTkFrame(self.card_empresas, fg_color="transparent")
        frame_pesquisa.grid(row=2, column=0, columnspan=2, padx=20, sticky="ew")
        frame_pesquisa.grid_columnconfigure(0, weight=1)

        self.input_pesquisa = ctk.CTkEntry(
            frame_pesquisa,
            height=38,
            corner_radius=10,
            placeholder_text="Pesquisar empresa...",
            fg_color=CORES["superficie"],
            border_color=CORES["borda"],
            text_color=CORES["texto"],
            placeholder_text_color=CORES["texto_secundario"],
            font=self.fonte_texto,
        )
        self.input_pesquisa.grid(row=0, column=0, padx=(0, 8), sticky="ew")
        self.input_pesquisa.bind("<KeyRelease>", self._agendar_filtro_empresas)

        self.btn_ordenar = self._botao_secundario(
            frame_pesquisa,
            "A → Z",
            self.alternar_ordem,
            width=72,
        )
        self.btn_ordenar.grid(row=0, column=1, padx=(0, 8))

        self.btn_recarregar = self._botao_secundario(
            frame_pesquisa,
            "Recarregar",
            lambda: self.carregar_empresas_em_thread(force_refresh=True),
            width=104,
        )
        self.btn_recarregar.grid(row=0, column=2)

        frame_acoes = ctk.CTkFrame(self.card_empresas, fg_color="transparent")
        frame_acoes.grid(
            row=3,
            column=0,
            columnspan=2,
            padx=20,
            pady=(10, 10),
            sticky="ew",
        )
        frame_acoes.grid_columnconfigure((0, 1), weight=1)

        self.btn_marcar_visiveis = self._botao_secundario(
            frame_acoes,
            "Marcar visíveis",
            self.marcar_empresas_visiveis,
            width=128,
        )
        self.btn_marcar_visiveis.grid(row=0, column=0, padx=(0, 4), pady=(0, 8), sticky="ew")

        self.btn_limpar = self._botao_secundario(
            frame_acoes,
            "Limpar seleção",
            self.limpar_empresas,
            width=122,
        )
        self.btn_limpar.grid(row=0, column=1, padx=(4, 0), pady=(0, 8), sticky="ew")

        self.btn_selecionar_planilha = self._botao_secundario(
            frame_acoes,
            "Selecionar por planilha",
            self.selecionar_empresas_por_planilha,
            width=158,
        )
        self.btn_selecionar_planilha.grid(row=1, column=0, padx=(0, 4), sticky="ew")

        self.btn_cadastro_cnpjs = self._botao_secundario(
            frame_acoes,
            "Editar CNPJs ou Pasta Domínio",
            self.abrir_cadastro_cnpjs,
            width=174,
        )
        self.btn_cadastro_cnpjs.grid(row=1, column=1, padx=(4, 0), sticky="ew")

        separador = ctk.CTkFrame(
            self.card_empresas,
            height=1,
            fg_color=CORES["borda"],
        )
        separador.grid(row=4, column=0, columnspan=2, padx=20, sticky="ew")

        self.frame_empresas = ctk.CTkScrollableFrame(
            self.card_empresas,
            height=280,
            fg_color=CORES["superficie"],
            corner_radius=12,
            scrollbar_button_color=CORES["vermelho_escuro"],
            scrollbar_button_hover_color=CORES["vermelho"],
        )
        self.frame_empresas.grid(
            row=5,
            column=0,
            columnspan=2,
            padx=20,
            pady=(12, 20),
            sticky="nsew",
        )

        self.montar_lista_empresas([])

    def abrir_cadastro_cnpjs(self) -> None:
        try:
            registros = listar_cadastro_cnpjs()
        except Exception as erro:
            messagebox.showerror("Erro ao abrir cadastro de CNPJs", str(erro))
            return

        if self.janela_cnpjs is not None and self.janela_cnpjs.winfo_exists():
            self.janela_cnpjs.lift()
            self.janela_cnpjs.focus_force()
            return

        janela = ctk.CTkToplevel(self)
        self.janela_cnpjs = janela
        janela.title("Cadastro de CNPJs")
        janela.geometry("1040x650")
        janela.minsize(880, 560)
        janela.configure(fg_color=CORES["fundo"])
        janela.transient(self)
        janela.grab_set()
        janela.grid_columnconfigure(0, weight=1)
        janela.grid_rowconfigure(2, weight=1)

        ctk.CTkLabel(
            janela,
            text="Cadastro de CNPJs",
            font=self.fonte_card,
            text_color=CORES["texto"],
        ).grid(row=0, column=0, padx=20, pady=(18, 4), sticky="w")
        ctk.CTkLabel(
            janela,
            text="Selecione uma empresa, edite o CNPJ e/ou a pasta e salve.",
            font=self.fonte_pequena,
            text_color=CORES["texto_secundario"],
        ).grid(row=1, column=0, padx=20, pady=(0, 12), sticky="w")

        quadro = ctk.CTkFrame(janela, fg_color=CORES["card"], corner_radius=12)
        quadro.grid(row=2, column=0, padx=20, sticky="nsew")
        quadro.grid_columnconfigure(0, weight=1)
        quadro.grid_rowconfigure(1, weight=1)

        pesquisa = ctk.CTkEntry(
            quadro,
            placeholder_text="Pesquisar empresa, CNPJ ou pasta...",
            height=38,
            fg_color=CORES["superficie"],
            border_color=CORES["borda"],
        )
        pesquisa.grid(row=0, column=0, padx=12, pady=12, sticky="ew")

        colunas = ("empresa", "cnpj", "pasta", "origem", "usuario", "data")
        tabela = ttk.Treeview(quadro, columns=colunas, show="headings", selectmode="browse")
        titulos = {
            "empresa": "Empresa", "cnpj": "CNPJ consulta", "pasta": "Pasta", "origem": "Origem",
            "usuario": "Atualizado por", "data": "Atualizado em",
        }
        larguras = {"empresa": 300, "cnpj": 120, "pasta": 160, "origem": 90, "usuario": 120, "data": 145}
        for coluna in colunas:
            tabela.heading(coluna, text=titulos[coluna])
            tabela.column(coluna, width=larguras[coluna], anchor="w")
        barra = ttk.Scrollbar(quadro, orient="vertical", command=tabela.yview)
        tabela.configure(yscrollcommand=barra.set)
        tabela.grid(row=1, column=0, padx=(12, 0), pady=(0, 12), sticky="nsew")
        barra.grid(row=1, column=1, padx=(0, 12), pady=(0, 12), sticky="ns")

        editor = ctk.CTkFrame(janela, fg_color="transparent")
        editor.grid(row=3, column=0, padx=20, pady=16, sticky="ew")
        editor.grid_columnconfigure(0, weight=1)
        empresa_selecionada = ctk.CTkLabel(
            editor, text="Selecione uma empresa na lista", anchor="w",
            font=self.fonte_label, text_color=CORES["texto"],
        )
        empresa_selecionada.grid(row=0, column=0, columnspan=3, pady=(0, 8), sticky="ew")
        entrada_cnpj = ctk.CTkEntry(
            editor, placeholder_text="CNPJ com 14 dígitos", height=40,
            fg_color=CORES["superficie"], border_color=CORES["borda"],
        )
        entrada_cnpj.grid(row=1, column=0, padx=(0, 10), sticky="ew")
        entrada_pasta = ctk.CTkEntry(
            editor, placeholder_text="Pasta", height=40,
            fg_color=CORES["superficie"], border_color=CORES["borda"],
        )
        entrada_pasta.grid(row=1, column=1, padx=(0, 10), sticky="ew")
        editor.grid_columnconfigure(1, weight=1)

        estado = {"nome": ""}

        def preencher_tabela(_evento: Any = None) -> None:
            termo = pesquisa.get().strip().casefold()
            tabela.delete(*tabela.get_children())
            for indice, registro in enumerate(registros):
                texto = f"{registro['nome']} {registro['cnpj']} {registro['pasta']}".casefold()
                if termo and termo not in texto:
                    continue
                tabela.insert(
                    "", "end", iid=str(indice),
                    values=(registro["nome"], registro["cnpj"], registro["pasta"], registro["origem"], registro["atualizado_por"], registro["atualizado_em"]),
                )

        def selecionar(_evento: Any = None) -> None:
            selecionados = tabela.selection()
            if not selecionados:
                return
            registro = registros[int(selecionados[0])]
            estado["nome"] = registro["nome"]
            empresa_selecionada.configure(text=registro["nome"])
            entrada_cnpj.delete(0, "end")
            entrada_cnpj.insert(0, registro["cnpj"])
            entrada_pasta.delete(0, "end")
            entrada_pasta.insert(0, registro["pasta"])

        def salvar() -> None:
            try:
                atualizado = salvar_cnpj_empresa(
                    estado["nome"], entrada_cnpj.get(), entrada_pasta.get()
                )
            except Exception as erro:
                messagebox.showerror("Não foi possível salvar", str(erro), parent=janela)
                return
            for indice, registro in enumerate(registros):
                if registro["nome"] == atualizado["nome"]:
                    registros[indice] = atualizado
                    break
            preencher_tabela()
            self.log(f"Dados do cadastro compartilhado atualizados: {atualizado['nome']}")
            messagebox.showinfo("Cadastro atualizado", "Dados salvos com sucesso.", parent=janela)
            self.carregar_empresas_em_thread(force_refresh=True)

        botao_salvar = ctk.CTkButton(
            editor, text="Salvar alterações", command=salvar, width=160, height=40,
            fg_color=CORES["vermelho"], hover_color=CORES["vermelho_hover"],
            font=self.fonte_botao,
        )
        botao_salvar.grid(row=1, column=2)
        pesquisa.bind("<KeyRelease>", preencher_tabela)
        tabela.bind("<<TreeviewSelect>>", selecionar)
        preencher_tabela()

    def selecionar_empresas_por_planilha(self) -> None:
        caminho = filedialog.askopenfilename(
            title="Selecione a planilha com a coluna CNPJ",
            filetypes=[("Planilhas Excel", "*.xlsx"), ("Todos os arquivos", "*.*")],
        )
        if not caminho:
            return
        try:
            encontradas, nao_encontrados = empresas_por_planilha(caminho, self.empresas)
        except Exception as erro:
            messagebox.showerror("Erro ao ler planilha", str(erro))
            return
        selecionadas = set(encontradas)
        for empresa, variavel in self.empresas_vars.items():
            variavel.set(empresa in selecionadas)
        self._atualizar_resumo_empresas()
        self.filtrar_empresas()
        mensagem = f"{len(encontradas)} empresa(s) selecionada(s) pela planilha."
        if nao_encontrados:
            mensagem += f" {len(nao_encontrados)} CNPJ(s) não foram encontrados no cadastro."
        self.log(mensagem)
        messagebox.showinfo("Seleção por planilha", mensagem)

    def _botao_secundario(
        self,
        parent: ctk.CTkBaseClass,
        texto: str,
        comando: Any,
        *,
        width: int,
    ) -> ctk.CTkButton:
        return ctk.CTkButton(
            parent,
            text=texto,
            command=comando,
            width=width,
            height=38,
            corner_radius=10,
            fg_color=CORES["superficie"],
            hover_color=CORES["superficie_hover"],
            border_width=1,
            border_color=CORES["borda"],
            text_color=CORES["texto"],
            font=self.fonte_pequena,
        )

    def _agendar_filtro_empresas(self, _evento: Any = None) -> None:
        if self._debounce_busca is not None:
            try:
                self.after_cancel(self._debounce_busca)
            except Exception:
                pass
        self._debounce_busca = self.after(160, self.filtrar_empresas)

    def carregar_empresas_em_thread(self, force_refresh: bool = False) -> None:
        if self._carregando_empresas or self._execucao_ativa:
            return

        self._carregando_empresas = True
        self.botao.configure(state="disabled")
        self.btn_recarregar.configure(state="disabled", text="Carregando...")
        self._atualizar_status("Carregando empresas", "alerta")
        self.log("Carregando lista de empresas pelo back-end...")

        threading.Thread(
            target=self._carregar_empresas,
            args=(force_refresh,),
            daemon=True,
        ).start()

    def _carregar_empresas(self, force_refresh: bool = False) -> None:
        try:
            empresas = get_empresas_ui(log=self.log, force_refresh=force_refresh)
            self._eventos_ui.put(("empresas_ok", empresas))
        except Exception as erro:
            self._eventos_ui.put(("empresas_erro", str(erro)))

    def set_empresas(self, empresas: list[str]) -> None:
        selecionadas = set(self.pegar_empresas_selecionadas())
        self.empresas = list(empresas)
        self.empresas_vars = {
            empresa: ctk.BooleanVar(value=empresa in selecionadas)
            for empresa in self.empresas
        }
        self.filtrar_empresas()
        self._atualizar_resumo_empresas()

        self._carregando_empresas = False
        self.btn_recarregar.configure(state="normal", text="Recarregar")
        self.botao.configure(state="normal" if empresas else "disabled")
        self.botao_dominio.configure(state="normal" if empresas else "disabled")

        if empresas:
            self._atualizar_status("Pronto", "sucesso")
            self.log(f"Lista carregada com {len(empresas)} empresa(s).")
        else:
            self._atualizar_status("Sem empresas", "alerta")
            self.log("Nenhuma empresa disponível foi encontrada pelo back-end.")

    def montar_lista_empresas(self, lista_empresas: list[str]) -> None:
        for widget in self.frame_empresas.winfo_children():
            widget.destroy()

        if not lista_empresas:
            mensagem = (
                "Nenhuma empresa encontrada para esta busca."
                if self.empresas
                else "Carregando empresas..."
            )
            ctk.CTkLabel(
                self.frame_empresas,
                text=mensagem,
                font=self.fonte_texto,
                text_color=CORES["texto_secundario"],
            ).pack(anchor="center", pady=28)
            return

        for empresa in lista_empresas:
            linha = ctk.CTkFrame(
                self.frame_empresas,
                fg_color="transparent",
                corner_radius=8,
            )
            linha.pack(fill="x", padx=3, pady=2)

            ctk.CTkCheckBox(
                linha,
                text=empresa,
                variable=self.empresas_vars[empresa],
                command=self._atualizar_resumo_empresas,
                checkbox_width=20,
                checkbox_height=20,
                corner_radius=6,
                border_color=CORES["borda"],
                fg_color=CORES["vermelho"],
                hover_color=CORES["vermelho_hover"],
                text_color=CORES["texto"],
                font=self.fonte_texto,
            ).pack(anchor="w", fill="x", padx=8, pady=7)

    def filtrar_empresas(self) -> None:
        self._debounce_busca = None
        termo = self.input_pesquisa.get().casefold().strip()
        empresas_filtradas = [
            empresa for empresa in self.empresas if termo in empresa.casefold()
        ]
        empresas_filtradas.sort(
            key=lambda nome: nome.casefold(),
            reverse=self.ordem_atual == "za",
        )
        self.montar_lista_empresas(empresas_filtradas)

    def alternar_ordem(self) -> None:
        self.ordem_atual = "za" if self.ordem_atual == "az" else "az"
        self.btn_ordenar.configure(text="Z → A" if self.ordem_atual == "za" else "A → Z")
        self.filtrar_empresas()

    def marcar_empresas_visiveis(self) -> None:
        termo = self.input_pesquisa.get().casefold().strip()
        for empresa, variavel in self.empresas_vars.items():
            if termo in empresa.casefold():
                variavel.set(True)
        self._atualizar_resumo_empresas()

    def limpar_empresas(self) -> None:
        for variavel in self.empresas_vars.values():
            variavel.set(False)
        self._atualizar_resumo_empresas()

    def pegar_empresas_selecionadas(self) -> list[str]:
        return [
            empresa
            for empresa, variavel in self.empresas_vars.items()
            if variavel.get()
        ]

    def _atualizar_resumo_empresas(self) -> None:
        quantidade = len(self.pegar_empresas_selecionadas())
        total = len(self.empresas)
        self.label_contador_empresas.configure(
            text=f"{quantidade} de {total} selecionada(s)"
        )

    # ============================================================
    # CONFIGURAÇÕES
    # ============================================================

    def criar_area_periodo(self) -> None:
        card = self._novo_card(
            self.painel_configuracao,
            "Período e tipo de nota",
            "Configurações exclusivas do download comum.",
        )
        card.grid(row=1, column=0, pady=(0, 12), sticky="ew")

        frame_datas = ctk.CTkFrame(card, fg_color="transparent")
        frame_datas.grid(row=2, column=0, padx=20, sticky="ew")
        frame_datas.grid_columnconfigure((0, 1), weight=1)

        self.input_data_de = self._criar_campo_data(frame_datas, "Data inicial", 0)
        self.input_data_ate = self._criar_campo_data(frame_datas, "Data final", 1)

        hoje = dt.date.today()
        primeiro_dia = hoje.replace(day=1)
        self.input_data_de.set_date(primeiro_dia)
        self.input_data_ate.set_date(hoje)

        ctk.CTkLabel(
            card,
            text="Filtrar período por",
            font=self.fonte_label,
            text_color=CORES["texto"],
        ).grid(row=3, column=0, padx=20, pady=(16, 7), sticky="w")

        self.criterio_data = ctk.StringVar(value="Emissão")
        self.segmento_criterio_data = ctk.CTkSegmentedButton(
            card,
            values=["Emissão", "Competência"],
            variable=self.criterio_data,
            height=38,
            corner_radius=10,
            selected_color=CORES["vermelho"],
            selected_hover_color=CORES["vermelho_hover"],
            unselected_color=CORES["superficie"],
            unselected_hover_color=CORES["superficie_hover"],
            text_color=CORES["texto"],
            font=self.fonte_texto,
        )
        self.segmento_criterio_data.grid(
            row=4, column=0, padx=20, pady=(0, 12), sticky="ew"
        )

        ctk.CTkLabel(
            card,
            text="Tipo de nota",
            font=self.fonte_label,
            text_color=CORES["texto"],
        ).grid(row=5, column=0, padx=20, pady=(4, 7), sticky="w")

        self.radio_tipo = ctk.StringVar(value="Emitidas")
        self.segmento_tipo = ctk.CTkSegmentedButton(
            card,
            values=["Emitidas", "Recebidas", "Ambas"],
            variable=self.radio_tipo,
            height=38,
            corner_radius=10,
            selected_color=CORES["vermelho"],
            selected_hover_color=CORES["vermelho_hover"],
            unselected_color=CORES["superficie"],
            unselected_hover_color=CORES["superficie_hover"],
            text_color=CORES["texto"],
            font=self.fonte_texto,
        )
        self.segmento_tipo.grid(row=6, column=0, padx=20, pady=(0, 20), sticky="ew")

    def _criar_campo_data(
        self,
        parent: ctk.CTkBaseClass,
        titulo: str,
        coluna: int,
    ) -> DateEntry:
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.grid(
            row=0,
            column=coluna,
            padx=(0, 6) if coluna == 0 else (6, 0),
            sticky="ew",
        )
        ctk.CTkLabel(
            frame,
            text=titulo,
            font=self.fonte_pequena,
            text_color=CORES["texto_secundario"],
        ).pack(anchor="w", pady=(0, 5))
        campo = DateEntry(
            frame,
            date_pattern="dd/mm/yyyy",
            style="NFSe.DateEntry",
            state="readonly",
            font=("Segoe UI", 10),
            borderwidth=0,
        )
        campo.pack(fill="x", ipady=4)
        return campo

    def criar_area_arquivos(self) -> None:
        card = self._novo_card(
            self.painel_configuracao,
            "Arquivos para gerar",
            "Combine livremente os formatos de saída.",
        )
        card.grid(row=0, column=0, pady=(0, 12), sticky="ew")

        self.check_xml = ctk.BooleanVar(value=True)
        self.check_pdf = ctk.BooleanVar(value=False)
        self.check_relatorio = ctk.BooleanVar(value=False)

        opcoes = (
            ("XML", "Arquivo fiscal original", self.check_xml),
            ("PDF", "Representação visual da NFS-e", self.check_pdf),
            (
                "Gerar relatório Excel (.xlsx)",
                "Todas as notas aprovadas, separadas por empresa",
                self.check_relatorio,
            ),
        )

        self.checkboxes_saida: list[ctk.CTkCheckBox] = []
        for indice, (titulo, descricao, variavel) in enumerate(opcoes, start=2):
            linha = ctk.CTkFrame(
                card,
                fg_color=CORES["superficie"],
                corner_radius=10,
                border_width=1,
                border_color=CORES["borda"],
            )
            linha.grid(
                row=indice,
                column=0,
                padx=20,
                pady=(0, 8 if indice < 4 else 18),
                sticky="ew",
            )
            linha.grid_columnconfigure(1, weight=1)

            checkbox = ctk.CTkCheckBox(
                linha,
                text="",
                width=24,
                variable=variavel,
                checkbox_width=21,
                checkbox_height=21,
                corner_radius=6,
                border_color=CORES["borda"],
                fg_color=CORES["vermelho"],
                hover_color=CORES["vermelho_hover"],
            )
            checkbox.grid(row=0, column=0, rowspan=2, padx=(14, 6), pady=13)
            self.checkboxes_saida.append(checkbox)

            ctk.CTkLabel(
                linha,
                text=titulo,
                font=self.fonte_label,
                text_color=CORES["texto"],
            ).grid(row=0, column=1, padx=(0, 14), pady=(9, 0), sticky="sw")
            ctk.CTkLabel(
                linha,
                text=descricao,
                font=self.fonte_pequena,
                text_color=CORES["texto_secundario"],
            ).grid(row=1, column=1, padx=(0, 14), pady=(0, 9), sticky="nw")

    def criar_area_diretorio(self) -> None:
        card = self._novo_card(
            self.painel_configuracao,
            "Pasta de destino",
            "Cada empresa receberá sua própria pasta organizada.",
        )
        card.grid(row=2, column=0, pady=(0, 2), sticky="ew")

        caminho_frame = ctk.CTkFrame(
            card,
            fg_color=CORES["superficie"],
            corner_radius=10,
            border_width=1,
            border_color=CORES["borda"],
        )
        caminho_frame.grid(row=2, column=0, padx=20, pady=(0, 10), sticky="ew")
        caminho_frame.grid_columnconfigure(0, weight=1)

        self.label_diretorio = ctk.CTkLabel(
            caminho_frame,
            text="Nenhuma pasta selecionada",
            anchor="w",
            justify="left",
            font=self.fonte_pequena,
            text_color=CORES["texto_secundario"],
        )
        self.label_diretorio.grid(row=0, column=0, padx=13, pady=12, sticky="ew")

        self.btn_diretorio = ctk.CTkButton(
            card,
            text="Selecionar pasta",
            command=self.selecionar_diretorio,
            height=38,
            corner_radius=10,
            fg_color=CORES["vermelho_suave"],
            hover_color=CORES["vermelho_escuro"],
            border_width=1,
            border_color=CORES["vermelho_escuro"],
            text_color=CORES["texto"],
            font=self.fonte_label,
        )
        self.btn_diretorio.grid(row=3, column=0, padx=20, pady=(0, 20), sticky="ew")

    # ============================================================
    # AÇÃO E LOGS
    # ============================================================

    def _criar_barra_acao(self) -> None:
        barra = ctk.CTkFrame(
            self,
            fg_color=CORES["card"],
            corner_radius=16,
            border_width=1,
            border_color=CORES["borda"],
        )
        barra.grid(row=2, column=0, padx=24, pady=(0, 12), sticky="ew")
        barra.grid_columnconfigure(1, weight=1)

        self.progresso = ctk.CTkProgressBar(
            barra,
            width=150,
            height=8,
            mode="indeterminate",
            progress_color=CORES["vermelho"],
            fg_color=CORES["superficie"],
        )
        self.progresso.grid(row=0, column=0, padx=(18, 13), pady=22)
        self.progresso.set(0)

        self.label_acao = ctk.CTkLabel(
            barra,
            text="Configure a consulta e escolha os arquivos desejados.",
            font=self.fonte_pequena,
            text_color=CORES["texto_secundario"],
            anchor="w",
        )
        self.label_acao.grid(row=0, column=1, sticky="ew")

        self.botao = ctk.CTkButton(
            barra,
            text="Iniciar processamento",
            command=self.iniciar_robo,
            width=220,
            height=44,
            corner_radius=12,
            state="disabled",
            fg_color=CORES["vermelho"],
            hover_color=CORES["vermelho_hover"],
            text_color="#FFFFFF",
            font=self.fonte_botao,
        )
        self.botao.grid(row=0, column=2, padx=14, pady=10)

        self.botao_dominio = ctk.CTkButton(
            barra,
            text="Prestadas para o Domínio",
            command=self.iniciar_robo_dominio,
            width=205,
            height=44,
            corner_radius=12,
            state="disabled",
            fg_color=CORES["vermelho_escuro"],
            hover_color=CORES["vermelho_hover"],
            text_color="#FFFFFF",
            font=self.fonte_botao,
        )
        self.botao_dominio.grid(row=0, column=3, padx=(0, 14), pady=10)

    def criar_area_log(self) -> None:
        self.log_frame = ctk.CTkFrame(
            self,
            fg_color=CORES["card"],
            corner_radius=16,
            border_width=1,
            border_color=CORES["borda"],
        )
        self.log_frame.grid(row=3, column=0, padx=24, pady=(0, 20), sticky="ew")
        self.log_frame.grid_columnconfigure(0, weight=1)

        topo = ctk.CTkFrame(self.log_frame, fg_color="transparent")
        topo.grid(row=0, column=0, padx=16, pady=(11, 7), sticky="ew")
        topo.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            topo,
            text="●  Log de execução",
            font=self.fonte_label,
            text_color=CORES["texto"],
        ).grid(row=0, column=0, sticky="w")

        self.btn_aumentar_logs = self._botao_secundario(
            topo,
            "Abrir histórico",
            self.abrir_logs_completos,
            width=126,
        )
        self.btn_aumentar_logs.grid(row=0, column=1, sticky="e")

        self.caixa_log = ctk.CTkTextbox(
            self.log_frame,
            height=92,
            wrap="word",
            corner_radius=10,
            fg_color=CORES["superficie"],
            border_width=1,
            border_color=CORES["borda"],
            text_color="#CBD5E1",
            font=ctk.CTkFont("Consolas", 11),
        )
        self.caixa_log.grid(row=1, column=0, padx=16, pady=(0, 14), sticky="ew")
        self.caixa_log.configure(state="disabled")

        self.log("Aguardando carregamento das empresas...")

    def abrir_logs_completos(self) -> None:
        try:
            if self.janela_logs is not None and self.janela_logs.winfo_exists():
                self.janela_logs.focus()
                self.janela_logs.lift()
                return
        except Exception:
            pass

        self.janela_logs = ctk.CTkToplevel(self)
        self.janela_logs.title("Histórico de execução")
        self.janela_logs.geometry("1000x650")
        self.janela_logs.minsize(720, 420)
        self.janela_logs.configure(fg_color=CORES["fundo"])
        self.janela_logs.transient(self)

        cabecalho = ctk.CTkFrame(
            self.janela_logs,
            fg_color=CORES["card"],
            corner_radius=14,
        )
        cabecalho.pack(fill="x", padx=16, pady=(16, 10))
        ctk.CTkLabel(
            cabecalho,
            text="Histórico completo",
            font=self.fonte_card,
            text_color=CORES["texto"],
        ).pack(anchor="w", padx=16, pady=13)

        self.caixa_log_completa = ctk.CTkTextbox(
            self.janela_logs,
            wrap="none",
            fg_color=CORES["card"],
            border_width=1,
            border_color=CORES["borda"],
            text_color="#CBD5E1",
            font=ctk.CTkFont("Consolas", 12),
        )
        self.caixa_log_completa.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        self.caixa_log_completa.insert(
            "end",
            "\n".join(self.log_buffer) + ("\n" if self.log_buffer else ""),
        )
        self.caixa_log_completa.see("end")
        self.caixa_log_completa.configure(state="disabled")

    # ============================================================
    # COLETA E EXECUÇÃO
    # ============================================================

    def selecionar_diretorio(self) -> None:
        diretorio = filedialog.askdirectory(title="Selecione o diretório de saída")
        if diretorio:
            self.diretorio_selecionado = diretorio
            self.label_diretorio.configure(
                text=diretorio,
                text_color=CORES["texto"],
            )

    def coletar_dados_tela(self) -> dict[str, Any]:
        return {
            "empresas": self.pegar_empresas_selecionadas(),
            "data_de": self.input_data_de.get(),
            "data_ate": self.input_data_ate.get(),
            "gerar_xml": self.check_xml.get(),
            "gerar_pdf": self.check_pdf.get(),
            "gerar_relatorio": self.check_relatorio.get(),
            "tipo_nota": self.radio_tipo.get(),
            "criterio_data": self.criterio_data.get(),
            "diretorio": self.diretorio_selecionado,
        }

    def validar_dados_tela(self, dados: dict[str, Any]) -> bool:
        if not dados["empresas"]:
            messagebox.showwarning("Atenção", "Selecione pelo menos uma empresa.")
            return False

        if not any(
            (
                dados["gerar_xml"],
                dados["gerar_pdf"],
                dados["gerar_relatorio"],
            )
        ):
            messagebox.showwarning(
                "Atenção",
                "Selecione XML, PDF e/ou Relatório Excel.",
            )
            return False

        if not dados["diretorio"]:
            messagebox.showwarning("Atenção", "Selecione um diretório de saída.")
            return False

        try:
            data_de = dt.datetime.strptime(dados["data_de"], "%d/%m/%Y").date()
            data_ate = dt.datetime.strptime(dados["data_ate"], "%d/%m/%Y").date()
        except Exception:
            messagebox.showwarning(
                "Atenção",
                "Informe datas válidas no formato dd/mm/aaaa.",
            )
            return False

        if data_de > data_ate:
            messagebox.showwarning(
                "Atenção",
                "A data inicial não pode ser maior que a data final.",
            )
            return False
        return True

    def iniciar_robo(self) -> None:
        if self._execucao_ativa:
            return

        dados = self.coletar_dados_tela()
        if not self.validar_dados_tela(dados):
            return

        self._execucao_ativa = True
        self._definir_controles_habilitados(False)
        self.botao.configure(text="Processando...", state="disabled")
        self.label_acao.configure(text="Consultando o ADN e preparando os arquivos...")
        self.progresso.start()
        self._atualizar_status("Processando", "alerta")
        self.log("Iniciando execução do robô...")

        threading.Thread(
            target=self._executar_robo_em_thread,
            args=(dados,),
            daemon=True,
        ).start()

    def iniciar_robo_dominio(self) -> None:
        if self._execucao_ativa:
            return
        empresas = self.pegar_empresas_selecionadas()
        if not empresas:
            messagebox.showwarning("Atenção", "Selecione pelo menos uma empresa.")
            return

        janela = ctk.CTkToplevel(self)
        janela.title("Prestadas para o Domínio")
        janela.geometry("460x300")
        janela.resizable(False, False)
        janela.configure(fg_color=CORES["fundo"])
        janela.transient(self)
        janela.grab_set()
        janela.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkLabel(
            janela,
            text="Período por competência",
            font=self.fonte_card,
            text_color=CORES["texto"],
        ).grid(row=0, column=0, columnspan=2, padx=24, pady=(24, 5), sticky="w")
        ctk.CTkLabel(
            janela,
            text=(
                f"{len(empresas)} empresa(s) selecionada(s)."
            ),
            font=self.fonte_pequena,
            text_color=CORES["texto_secundario"],
            wraplength=410,
            justify="left",
        ).grid(row=1, column=0, columnspan=2, padx=24, pady=(0, 20), sticky="w")

        meses = [
            "01 - Janeiro", "02 - Fevereiro", "03 - Março", "04 - Abril",
            "05 - Maio", "06 - Junho", "07 - Julho", "08 - Agosto",
            "09 - Setembro", "10 - Outubro", "11 - Novembro", "12 - Dezembro",
        ]
        hoje = dt.date.today()
        mes_var = ctk.StringVar(value=meses[hoje.month - 1])
        ano_var = ctk.StringVar(value=str(hoje.year))

        ctk.CTkLabel(janela, text="Mês", font=self.fonte_label).grid(
            row=2, column=0, padx=(24, 8), pady=(0, 6), sticky="w"
        )
        ctk.CTkLabel(janela, text="Ano", font=self.fonte_label).grid(
            row=2, column=1, padx=(8, 24), pady=(0, 6), sticky="w"
        )
        seletor_mes = ctk.CTkOptionMenu(
            janela, values=meses, variable=mes_var, height=40,
            fg_color=CORES["superficie"], button_color=CORES["vermelho_escuro"],
            button_hover_color=CORES["vermelho"],
        )
        seletor_mes.grid(row=3, column=0, padx=(24, 8), sticky="ew")
        anos = [str(ano) for ano in range(hoje.year - 6, hoje.year + 2)]
        seletor_ano = ctk.CTkOptionMenu(
            janela, values=anos, variable=ano_var, height=40,
            fg_color=CORES["superficie"], button_color=CORES["vermelho_escuro"],
            button_hover_color=CORES["vermelho"],
        )
        seletor_ano.grid(row=3, column=1, padx=(8, 24), sticky="ew")

        def confirmar() -> None:
            mes = int(mes_var.get().split("-", 1)[0].strip())
            ano = int(ano_var.get())
            ultimo_dia = calendar.monthrange(ano, mes)[1]
            dados = {
                "empresas": empresas,
                "data_de": f"01/{mes:02d}/{ano}",
                "data_ate": f"{ultimo_dia:02d}/{mes:02d}/{ano}",
            }
            janela.grab_release()
            janela.destroy()
            self._iniciar_execucao_dominio(dados)

        ctk.CTkButton(
            janela,
            text="Iniciar download",
            command=confirmar,
            height=42,
            fg_color=CORES["vermelho"],
            hover_color=CORES["vermelho_hover"],
            font=self.fonte_botao,
        ).grid(row=4, column=0, columnspan=2, padx=24, pady=28, sticky="ew")

    def _iniciar_execucao_dominio(self, dados: dict[str, Any]) -> None:
        if self._execucao_ativa:
            return

        self._execucao_ativa = True
        self._definir_controles_habilitados(False)
        self.botao_dominio.configure(text="Processando Domínio...", state="disabled")
        self.label_acao.configure(text="Baixando somente notas prestadas para o Domínio...")
        self.progresso.start()
        self._atualizar_status("Processando", "alerta")
        self.log("Iniciando download de prestadas para o Domínio...")
        threading.Thread(
            target=self._executar_dominio_em_thread,
            args=(dados,),
            daemon=True,
        ).start()

    def _executar_dominio_em_thread(self, dados: dict[str, Any]) -> None:
        try:
            resultado = executar_prestadas_dominio_backend(dados, log=self.log)
            self._eventos_ui.put(("resultado", resultado))
        except Exception as erro:
            self._eventos_ui.put(("execucao_erro", str(erro)))
        finally:
            self._eventos_ui.put(("execucao_fim", None))

    def _executar_robo_em_thread(self, dados: dict[str, Any]) -> None:
        try:
            resultado = executar_robo_backend(dados, log=self.log)
            self._eventos_ui.put(("resultado", resultado))
        except Exception as erro:
            self._eventos_ui.put(("execucao_erro", str(erro)))
        finally:
            self._eventos_ui.put(("execucao_fim", None))

    def _definir_controles_habilitados(self, habilitados: bool) -> None:
        estado = "normal" if habilitados else "disabled"
        for controle in (
            self.input_pesquisa,
            self.btn_ordenar,
            self.btn_recarregar,
            self.btn_marcar_visiveis,
            self.btn_limpar,
            self.btn_selecionar_planilha,
            self.btn_cadastro_cnpjs,
            self.segmento_criterio_data,
            self.segmento_tipo,
            self.btn_diretorio,
            self.botao_dominio,
            *self.checkboxes_saida,
        ):
            try:
                controle.configure(state=estado)
            except Exception:
                pass

        for campo_data in (self.input_data_de, self.input_data_ate):
            try:
                campo_data.configure(state="readonly" if habilitados else "disabled")
            except Exception:
                pass

        for checkbox in self.frame_empresas.winfo_children():
            for filho in checkbox.winfo_children():
                try:
                    filho.configure(state=estado)
                except Exception:
                    pass

    def _liberar_interface(self) -> None:
        self._execucao_ativa = False
        self.progresso.stop()
        self.progresso.set(0)
        self._definir_controles_habilitados(True)
        self.botao.configure(
            state="normal" if self.empresas else "disabled",
            text="Iniciar processamento",
        )
        self.botao_dominio.configure(
            state="normal" if self.empresas else "disabled",
            text="Prestadas para o Domínio",
        )
        self.label_acao.configure(
            text="Configure a consulta e escolha os arquivos desejados."
        )

    # ============================================================
    # FILA SEGURA DA INTERFACE
    # ============================================================

    def log(self, mensagem: str) -> None:
        """Pode ser chamada por qualquer thread; a escrita ocorre na thread Tk."""

        self._eventos_ui.put(("log", str(mensagem)))

    def _processar_eventos_ui(self) -> None:
        if self._fechando:
            return

        processados = 0
        while processados < 250:
            try:
                tipo, payload = self._eventos_ui.get_nowait()
            except queue.Empty:
                break
            processados += 1

            if tipo == "log":
                self._escrever_log(str(payload))
            elif tipo == "empresas_ok":
                self.set_empresas(list(payload))
            elif tipo == "empresas_erro":
                self._carregando_empresas = False
                self.btn_recarregar.configure(state="normal", text="Recarregar")
                self._atualizar_status("Falha ao carregar", "erro")
                self._escrever_log(f"Erro ao carregar empresas: {payload}")
                messagebox.showerror("Erro ao carregar empresas", str(payload))
            elif tipo == "resultado":
                self._exibir_resultado(payload)
            elif tipo == "execucao_erro":
                self._atualizar_status("Falha", "erro")
                self._escrever_log(f"Erro durante a execução: {payload}")
                messagebox.showerror("Erro", str(payload))
            elif tipo == "execucao_fim":
                self._liberar_interface()

        if not self._fechando:
            self.after(80, self._processar_eventos_ui)

    def _escrever_log(self, texto: str) -> None:
        self.log_buffer.append(texto)

        self.caixa_log.configure(state="normal")
        self.caixa_log.insert("end", f"{texto}\n")
        self.caixa_log.see("end")
        self.caixa_log.configure(state="disabled")

        try:
            if (
                self.caixa_log_completa is not None
                and self.caixa_log_completa.winfo_exists()
            ):
                self.caixa_log_completa.configure(state="normal")
                self.caixa_log_completa.insert("end", f"{texto}\n")
                self.caixa_log_completa.see("end")
                self.caixa_log_completa.configure(state="disabled")
        except Exception:
            pass

    def _exibir_resultado(self, resultado: dict[str, Any]) -> None:
        status = resultado.get("status")
        mensagem = resultado.get("mensagem", "Processamento finalizado.")
        if status not in {"sucesso", "sem_dados", "parcial", "falha"}:
            status = "falha"
            mensagem = f"O back-end retornou um estado inválido. {mensagem}"

        if status == "falha":
            self._atualizar_status("Falha", "erro")
            messagebox.showerror("Falha", mensagem)
        elif status == "parcial":
            self._atualizar_status("Concluído parcialmente", "alerta")
            messagebox.showwarning("Concluído parcialmente", mensagem)
        elif status == "sem_dados":
            self._atualizar_status("Sem novos documentos", "alerta")
            messagebox.showinfo("Sem dados", mensagem)
        else:
            self._atualizar_status("Concluído", "sucesso")
            messagebox.showinfo("Finalizado", mensagem)

    def _atualizar_status(self, texto: str, tipo: str) -> None:
        cor = {
            "sucesso": CORES["sucesso"],
            "alerta": CORES["alerta"],
            "erro": CORES["erro"],
        }.get(tipo, CORES["texto_secundario"])
        self.status_label.configure(text=f"●  {texto}", text_color=cor)

    def _ao_fechar(self) -> None:
        if self._execucao_ativa and not messagebox.askyesno(
            "Processamento em andamento",
            "Há uma execução em andamento. Deseja fechar o aplicativo mesmo assim?",
        ):
            return
        self._fechando = True
        self.destroy()


def main() -> None:
    ctk.set_appearance_mode("dark")
    app = DownloadNFSeApp()
    app.mainloop()


if __name__ == "__main__":
    main()
