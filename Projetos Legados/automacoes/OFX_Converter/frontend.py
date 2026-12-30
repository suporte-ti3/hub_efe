"""
Mockup de interface para um Gerador de OFX.

Requisitos:
    pip install customtkinter

Este arquivo contém apenas o front-end e dados simulados.
As funções que devem receber o backend estão identificadas com comentários.
"""

import os
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
import customtkinter as ctk

from Models import MODEL_NAMES, convert_model


# ---------------------------------------------------------------------
# CONFIGURAÇÃO VISUAL GLOBAL
# ---------------------------------------------------------------------
ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")


class OFXGeneratorApp(ctk.CTk):
    """Janela principal do aplicativo."""

    # Cores do tema
    RED = "#D71920"
    RED_HOVER = "#B8141A"
    RED_LIGHT = "#FDEBEC"
    TEXT = "#20242A"
    MUTED = "#667085"
    BORDER = "#E5E7EB"
    BACKGROUND = "#F7F8FA"
    WHITE = "#FFFFFF"
    SUCCESS = "#159447"

    def __init__(self):
        super().__init__()

        # -------------------------------------------------------------
        # ESTADO DA APLICAÇÃO
        # -------------------------------------------------------------
        self.selected_model = ""
        self.selected_statement = ""
        self.selected_output = ""

        # Usado para bloquear cliques durante as animações.
        self.is_animating = False

        # -------------------------------------------------------------
        # CONFIGURAÇÃO DA JANELA
        # -------------------------------------------------------------
        self.title("Gerador de OFX")
        self.geometry("1050x720")
        self.minsize(900, 650)
        self.configure(fg_color=self.BACKGROUND)

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self._create_header()
        self._create_content()
        self._create_footer()

        # Exibe a primeira etapa.
        self.show_step(1, animate=False)

    # -----------------------------------------------------------------
    # CONSTRUÇÃO DA INTERFACE
    # -----------------------------------------------------------------
    def _create_header(self):
        """Cria o cabeçalho superior."""
        header = ctk.CTkFrame(
            self,
            height=64,
            corner_radius=0,
            fg_color=self.WHITE,
            border_width=1,
            border_color=self.BORDER,
        )
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(1, weight=1)

        logo = ctk.CTkLabel(
            header,
            text="▣",
            width=36,
            height=36,
            corner_radius=8,
            fg_color=self.RED,
            text_color=self.WHITE,
            font=ctk.CTkFont(size=21, weight="bold"),
        )
        logo.grid(row=0, column=0, padx=(24, 12), pady=14)

        title = ctk.CTkLabel(
            header,
            text="Gerador de OFX",
            text_color=self.TEXT,
            font=ctk.CTkFont(size=20, weight="bold"),
        )
        title.grid(row=0, column=1, sticky="w")

    def _create_content(self):
        """Cria a região central da aplicação."""
        self.content = ctk.CTkFrame(
            self,
            fg_color="transparent",
            corner_radius=0,
        )
        self.content.grid(row=1, column=0, sticky="nsew", padx=36, pady=20)
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(3, weight=1)

        self.main_title = ctk.CTkLabel(
            self.content,
            text="Gerar arquivo OFX",
            text_color=self.RED,
            font=ctk.CTkFont(size=31, weight="bold"),
        )
        self.main_title.grid(row=0, column=0, pady=(6, 4))

        subtitle = ctk.CTkLabel(
            self.content,
            text="Siga os passos abaixo para gerar o arquivo OFX do seu extrato bancário.",
            text_color=self.MUTED,
            font=ctk.CTkFont(size=15),
        )
        subtitle.grid(row=1, column=0, pady=(0, 18))

        self._create_step_indicator()

        # Área onde os cartões de cada etapa serão mostrados.
        self.card_host = ctk.CTkFrame(
            self.content,
            fg_color="transparent",
            corner_radius=0,
        )
        self.card_host.grid(row=3, column=0, sticky="nsew", pady=(18, 6))
        self.card_host.grid_columnconfigure(0, weight=1)
        self.card_host.grid_rowconfigure(0, weight=1)

        self.step_frames = {
            1: self._build_model_step(),
            2: self._build_statement_step(),
            3: self._build_output_step(),
        }

    def _create_step_indicator(self):
        """Cria o indicador visual das três etapas."""
        indicator = ctk.CTkFrame(
            self.content,
            fg_color="transparent",
            height=120,
        )
        indicator.grid(row=2, column=0, sticky="ew")
        indicator.grid_columnconfigure((0, 2, 4), weight=0)
        indicator.grid_columnconfigure((1, 3), weight=1)

        self.step_widgets = {}

        for index, name in enumerate(("Modelo", "Extrato", "Saída"), start=1):
            column = (index - 1) * 2

            holder = ctk.CTkFrame(indicator, fg_color="transparent")
            holder.grid(row=0, column=column, padx=8)

            circle = ctk.CTkLabel(
                holder,
                text=str(index),
                width=58,
                height=58,
                corner_radius=29,
                fg_color=self.WHITE,
                text_color=self.RED,
                border_width=2,
                border_color=self.RED,
                font=ctk.CTkFont(size=18, weight="bold"),
            )
            circle.pack()

            label = ctk.CTkLabel(
                holder,
                text=name,
                text_color=self.TEXT,
                font=ctk.CTkFont(size=14, weight="bold"),
            )
            label.pack(pady=(7, 0))

            self.step_widgets[index] = (circle, label)

            if index < 3:
                line = ctk.CTkFrame(
                    indicator,
                    height=3,
                    fg_color=self.BORDER,
                    corner_radius=2,
                )
                line.grid(row=0, column=column + 1, sticky="ew", padx=6)
                setattr(self, f"progress_line_{index}", line)

    def _create_footer(self):
        """Cria a barra inferior de status."""
        footer = ctk.CTkFrame(
            self,
            height=52,
            corner_radius=0,
            fg_color=self.WHITE,
            border_width=1,
            border_color=self.BORDER,
        )
        footer.grid(row=2, column=0, sticky="ew")
        footer.grid_columnconfigure(1, weight=1)

        self.status_icon = ctk.CTkLabel(
            footer,
            text="✓",
            width=24,
            height=24,
            corner_radius=12,
            fg_color=self.SUCCESS,
            text_color=self.WHITE,
            font=ctk.CTkFont(size=13, weight="bold"),
        )
        self.status_icon.grid(row=0, column=0, padx=(22, 8), pady=13)

        self.status_label = ctk.CTkLabel(
            footer,
            text="Selecione o modelo do extrato.",
            text_color=self.MUTED,
            font=ctk.CTkFont(size=13),
        )
        self.status_label.grid(row=0, column=1, sticky="w")

        version = ctk.CTkLabel(
            footer,
            text="Versão 1.0.0",
            text_color=self.MUTED,
            font=ctk.CTkFont(size=13),
        )
        version.grid(row=0, column=2, padx=22)

    # -----------------------------------------------------------------
    # CARTÕES DAS ETAPAS
    # -----------------------------------------------------------------
    def _base_card(self):
        """Cria o cartão padrão usado nas três etapas."""
        card = ctk.CTkFrame(
            self.card_host,
            fg_color=self.WHITE,
            corner_radius=16,
            border_width=1,
            border_color=self.BORDER,
        )
        card.grid_columnconfigure(0, weight=1)
        return card

    def _build_model_step(self):
        """Cria a etapa 1: seleção do modelo do extrato."""
        card = self._base_card()

        title = ctk.CTkLabel(
            card,
            text="1. Selecionar modelo de extrato",
            text_color=self.TEXT,
            font=ctk.CTkFont(size=20, weight="bold"),
        )
        title.grid(row=0, column=0, sticky="w", padx=34, pady=(32, 18))

        models = ["Selecione um modelo", *MODEL_NAMES]

        self.model_menu = ctk.CTkOptionMenu(
            card,
            values=models,
            command=self.on_model_selected,
            height=52,
            corner_radius=9,
            fg_color=self.WHITE,
            button_color=self.RED,
            button_hover_color=self.RED_HOVER,
            text_color=self.TEXT,
            dropdown_fg_color=self.WHITE,
            dropdown_text_color=self.TEXT,
            dropdown_hover_color=self.RED_LIGHT,
            font=ctk.CTkFont(size=15),
        )
        self.model_menu.set(models[0])
        self.model_menu.grid(row=1, column=0, sticky="ew", padx=34)

        self._create_info_box(
            card,
            row=2,
            text="Escolha o modelo que melhor corresponde ao seu extrato bancário.",
        )

        return card

    def _build_statement_step(self):
        """Cria a etapa 2: seleção do arquivo de extrato."""
        card = self._base_card()

        title = ctk.CTkLabel(
            card,
            text="2. Selecionar arquivo do extrato",
            text_color=self.TEXT,
            font=ctk.CTkFont(size=20, weight="bold"),
        )
        title.grid(row=0, column=0, sticky="w", padx=34, pady=(32, 12))

        self.selected_model_label = ctk.CTkLabel(
            card,
            text="Modelo selecionado: nenhum",
            text_color=self.MUTED,
            font=ctk.CTkFont(size=13),
        )
        self.selected_model_label.grid(row=1, column=0, sticky="w", padx=34, pady=(0, 18))

        file_row = ctk.CTkFrame(card, fg_color="transparent")
        file_row.grid(row=2, column=0, sticky="ew", padx=34)
        file_row.grid_columnconfigure(0, weight=1)

        self.statement_entry = ctk.CTkEntry(
            file_row,
            height=52,
            corner_radius=9,
            border_color=self.BORDER,
            placeholder_text="Nenhum arquivo selecionado",
            font=ctk.CTkFont(size=14),
        )
        self.statement_entry.grid(row=0, column=0, sticky="ew", padx=(0, 12))

        select_button = ctk.CTkButton(
            file_row,
            text="Selecionar",
            width=140,
            height=52,
            corner_radius=9,
            fg_color=self.RED,
            hover_color=self.RED_HOVER,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self.select_statement_file,
        )
        select_button.grid(row=0, column=1)

        self._create_info_box(
            card,
            row=3,
            text="Selecione um arquivo PDF, CSV, XLSX ou TXT contendo o extrato.",
        )

        back_button = ctk.CTkButton(
            card,
            text="← Voltar",
            width=110,
            height=40,
            fg_color="transparent",
            hover_color=self.RED_LIGHT,
            border_width=1,
            border_color=self.BORDER,
            text_color=self.TEXT,
            command=lambda: self.show_step(1),
        )
        back_button.grid(row=4, column=0, sticky="w", padx=34, pady=(0, 30))

        return card

    def _build_output_step(self):
        """Cria a etapa 3: seleção do destino e geração simulada."""
        card = self._base_card()

        title = ctk.CTkLabel(
            card,
            text="3. Selecionar local de saída",
            text_color=self.TEXT,
            font=ctk.CTkFont(size=20, weight="bold"),
        )
        title.grid(row=0, column=0, sticky="w", padx=34, pady=(32, 12))

        self.summary_label = ctk.CTkLabel(
            card,
            text="",
            justify="left",
            text_color=self.MUTED,
            font=ctk.CTkFont(size=13),
        )
        self.summary_label.grid(row=1, column=0, sticky="w", padx=34, pady=(0, 18))

        output_row = ctk.CTkFrame(card, fg_color="transparent")
        output_row.grid(row=2, column=0, sticky="ew", padx=34)
        output_row.grid_columnconfigure(0, weight=1)

        self.output_entry = ctk.CTkEntry(
            output_row,
            height=52,
            corner_radius=9,
            border_color=self.BORDER,
            placeholder_text="Nenhuma pasta selecionada",
            font=ctk.CTkFont(size=14),
        )
        self.output_entry.grid(row=0, column=0, sticky="ew", padx=(0, 12))

        output_button = ctk.CTkButton(
            output_row,
            text="Selecionar",
            width=140,
            height=52,
            corner_radius=9,
            fg_color=self.RED,
            hover_color=self.RED_HOVER,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self.select_output_folder,
        )
        output_button.grid(row=0, column=1)

        self._create_info_box(
            card,
            row=3,
            text="O arquivo OFX será salvo na pasta escolhida.",
        )

        actions = ctk.CTkFrame(card, fg_color="transparent")
        actions.grid(row=4, column=0, sticky="ew", padx=34, pady=(0, 30))
        actions.grid_columnconfigure(1, weight=1)

        back_button = ctk.CTkButton(
            actions,
            text="← Voltar",
            width=110,
            height=44,
            fg_color="transparent",
            hover_color=self.RED_LIGHT,
            border_width=1,
            border_color=self.BORDER,
            text_color=self.TEXT,
            command=lambda: self.show_step(2),
        )
        back_button.grid(row=0, column=0)

        self.generate_button = ctk.CTkButton(
            actions,
            text="Gerar OFX",
            width=180,
            height=48,
            corner_radius=10,
            fg_color="#BFC4CC",
            hover_color="#BFC4CC",
            font=ctk.CTkFont(size=15, weight="bold"),
            state="disabled",
            command=self.generate_ofx,
        )
        self.generate_button.grid(row=0, column=2)

        return card

    def _create_info_box(self, parent, row, text):
        """Cria uma caixa de informação reutilizável."""
        info = ctk.CTkFrame(
            parent,
            fg_color=self.RED_LIGHT,
            corner_radius=10,
        )
        info.grid(row=row, column=0, sticky="ew", padx=34, pady=24)
        info.grid_columnconfigure(1, weight=1)

        icon = ctk.CTkLabel(
            info,
            text="i",
            width=28,
            height=28,
            corner_radius=14,
            fg_color=self.WHITE,
            text_color=self.RED,
            font=ctk.CTkFont(size=15, weight="bold"),
        )
        icon.grid(row=0, column=0, padx=(18, 12), pady=18)

        label = ctk.CTkLabel(
            info,
            text=text,
            text_color=self.MUTED,
            anchor="w",
            font=ctk.CTkFont(size=13),
        )
        label.grid(row=0, column=1, sticky="ew", padx=(0, 18))

    # -----------------------------------------------------------------
    # EVENTOS DE SELEÇÃO
    # -----------------------------------------------------------------
    def on_model_selected(self, selected_value):
        """
        Executada quando o usuário seleciona um modelo.

        BACKEND:
        Aqui você pode armazenar um identificador interno do modelo ou
        carregar a classe responsável pela leitura daquele banco.
        """
        if selected_value == "Selecione um modelo":
            return

        self.selected_model = selected_value
        self.status_label.configure(text=f"Modelo selecionado: {selected_value}")

        # Pequeno atraso para o usuário perceber a seleção antes da transição.
        self.after(250, lambda: self.show_step(2))

    def select_statement_file(self):
        """
        Abre a janela para escolher o arquivo de extrato.

        BACKEND:
        O caminho salvo em self.selected_statement deve ser enviado para
        a função que lê e interpreta o extrato.
        """
        file_path = filedialog.askopenfilename(
            title="Selecionar extrato",
            filetypes=[
                ("PDF", "*.pdf"),
                ("Todos os arquivos", "*.*"),
            ],
        )

        # Se o usuário cancelar, não altera o estado.
        if not file_path:
            return

        self.selected_statement = file_path
        self.statement_entry.delete(0, tk.END)
        self.statement_entry.insert(0, os.path.basename(file_path))
        self.status_label.configure(text="Extrato selecionado com sucesso.")

        # Avança automaticamente para a última etapa.
        self.after(250, lambda: self.show_step(3))

    def select_output_folder(self):
        """
        Abre a janela para escolher a pasta onde o OFX será salvo.

        BACKEND:
        Use self.selected_output para montar o caminho final do arquivo.
        """
        folder_path = filedialog.askdirectory(
            title="Selecionar local de saída"
        )

        if not folder_path:
            return

        self.selected_output = folder_path
        self.output_entry.delete(0, tk.END)
        self.output_entry.insert(0, folder_path)

        # Libera o botão somente após uma pasta válida ser escolhida.
        self.generate_button.configure(
            state="normal",
            fg_color=self.RED,
            hover_color=self.RED_HOVER,
        )
        self.status_label.configure(text="Tudo pronto para gerar o arquivo OFX.")

        # Anima o botão para chamar atenção.
        self._pulse_generate_button()

    def generate_ofx(self):
        """
        Simula a geração do arquivo OFX.

        BACKEND:
        Substitua a parte simulada pela chamada da sua função real, por exemplo:

            gerar_ofx(
                modelo=self.selected_model,
                arquivo=self.selected_statement,
                pasta_saida=self.selected_output
            )

        É recomendável executar tarefas demoradas em uma thread para não
        travar a interface.
        """
        if not all((
            self.selected_model,
            self.selected_statement,
            self.selected_output,
        )):
            messagebox.showwarning(
                "Dados incompletos",
                "Preencha todas as etapas antes de gerar o arquivo.",
            )
            return

        self.generate_button.configure(
            state="disabled",
            text="Gerando...",
            fg_color="#BFC4CC",
        )
        self.status_label.configure(text="Processando o extrato...")

        threading.Thread(target=self._run_generation, daemon=True).start()

    def _run_generation(self):
        """Executa o conversor sem bloquear a janela."""
        output_name = os.path.splitext(os.path.basename(self.selected_statement))[0] + ".ofx"
        output_path = os.path.join(self.selected_output, output_name)
        try:
            convert_model(self.selected_model, self.selected_statement, output_path)
        except Exception as exc:
            self.after(0, lambda error=str(exc): self._finish_generation_error(error))
        else:
            self.after(0, lambda: self._finish_generation_success(output_path))

    def _finish_generation_success(self, output_path):
        """Atualiza a interface após a geração real do arquivo."""
        output_name = os.path.basename(output_path)

        self.generate_button.configure(
            state="normal",
            text="Gerar novamente",
            fg_color=self.RED,
            hover_color=self.RED_HOVER,
        )
        self.status_label.configure(text=f"OFX gerado: {output_name}")

        messagebox.showinfo(
            "Arquivo gerado",
            f"Conversão concluída!\n\nArquivo:\n{output_path}",
        )

    def _finish_generation_error(self, error):
        """Restaura os controles e mostra a falha do conversor."""
        self.generate_button.configure(
            state="normal",
            text="Tentar novamente",
            fg_color=self.RED,
            hover_color=self.RED_HOVER,
        )
        self.status_label.configure(text="Não foi possível gerar o arquivo OFX.")
        messagebox.showerror("Erro na conversão", error)

    # -----------------------------------------------------------------
    # NAVEGAÇÃO E ANIMAÇÕES
    # -----------------------------------------------------------------
    def show_step(self, step_number, animate=True):
        """
        Mostra uma etapa e esconde as demais.

        A animação é feita alterando gradualmente a posição horizontal
        do cartão, sem bibliotecas adicionais.
        """
        if self.is_animating:
            return

        target = self.step_frames[step_number]

        # Atualiza textos específicos de cada etapa.
        if step_number == 2:
            self.selected_model_label.configure(
                text=f"Modelo selecionado: {self.selected_model or 'nenhum'}"
            )

        if step_number == 3:
            statement_name = (
                os.path.basename(self.selected_statement)
                if self.selected_statement
                else "nenhum"
            )
            self.summary_label.configure(
                text=(
                    f"Modelo: {self.selected_model or 'nenhum'}\n"
                    f"Extrato: {statement_name}"
                )
            )

        # Esconde todos os cartões.
        for frame in self.step_frames.values():
            frame.grid_forget()

        self._update_step_indicator(step_number)

        if not animate:
            target.grid(row=0, column=0, sticky="nsew")
            return

        self.is_animating = True
        self._slide_in(target)

    def _slide_in(self, frame):
        """Faz o cartão entrar suavemente pela direita."""
        frame.place(
            relx=1.12,
            rely=0.5,
            anchor="center",
            relwidth=0.94,
            relheight=0.92,
        )

        def animate(position=1.12):
            new_position = position - 0.055

            if new_position <= 0.5:
                frame.place_forget()
                frame.grid(row=0, column=0, sticky="nsew")
                self.is_animating = False
                return

            frame.place_configure(relx=new_position)
            self.after(12, lambda: animate(new_position))

        animate()

    def _update_step_indicator(self, active_step):
        """Atualiza cores das etapas e das linhas de progresso."""
        for number, (circle, label) in self.step_widgets.items():
            if number < active_step:
                circle.configure(
                    text="✓",
                    fg_color=self.SUCCESS,
                    border_color=self.SUCCESS,
                    text_color=self.WHITE,
                )
                label.configure(text_color=self.SUCCESS)

            elif number == active_step:
                circle.configure(
                    text=str(number),
                    fg_color=self.RED,
                    border_color=self.RED,
                    text_color=self.WHITE,
                )
                label.configure(text_color=self.RED)

            else:
                circle.configure(
                    text=str(number),
                    fg_color=self.WHITE,
                    border_color=self.BORDER,
                    text_color=self.MUTED,
                )
                label.configure(text_color=self.MUTED)

        self.progress_line_1.configure(
            fg_color=self.SUCCESS if active_step > 1 else self.BORDER
        )
        self.progress_line_2.configure(
            fg_color=self.SUCCESS if active_step > 2 else self.BORDER
        )

    def _pulse_generate_button(self):
        """Cria uma animação curta de destaque no botão Gerar OFX."""
        colors = [self.RED, "#EF4444", self.RED, "#EF4444", self.RED]

        def pulse(index=0):
            if index >= len(colors):
                return

            self.generate_button.configure(fg_color=colors[index])
            self.after(100, lambda: pulse(index + 1))

        pulse()


# ---------------------------------------------------------------------
# INICIALIZAÇÃO
# ---------------------------------------------------------------------
if __name__ == "__main__":
    app = OFXGeneratorApp()
    app.mainloop()
