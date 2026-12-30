
import os
import customtkinter as ctk
from tkinter import filedialog, messagebox
import config as c
import os
import sys
import customtkinter as ctk
from tkinter import filedialog, messagebox
from PIL import Image, ImageTk
import config as c


class LoteFacilApp(ctk.CTk):

    def __init__(self, on_separate):
        super().__init__()

        self.on_separate = on_separate

        self.directory = ""
        self.total_files = 0

        # ======================================
        # CONFIGURAÇÕES DA JANELA
        # ======================================

        ctk.set_appearance_mode("dark")

        self.title(c.APP_NAME)
        self.geometry(f"{c.WINDOW_WIDTH}x{c.WINDOW_HEIGHT}")
        self.resizable(False, False)
        self._set_window_icon()

        self.configure(fg_color=c.COLORS["background"])

        self.protocol("WM_DELETE_WINDOW", self._on_close)

        # ======================================
        # VARIÁVEIS
        # ======================================

        self.rule = ctk.StringVar(value="Quantidade")
        self.folder_name = ctk.StringVar(
            value=c.DEFAULT_FOLDER_NAME
        )

        self.directory_var = ctk.StringVar(
            value="Nenhum diretório selecionado"
        )

        self.size_unit = ctk.StringVar(value="MB")
        self.date_period = ctk.StringVar(value="Mês")

        self.processing = False

        # ======================================
        # CONSTRUÇÃO DA INTERFACE
        # ======================================

        self._build_interface()

    # ==========================================
    # COMPONENTES
    # ==========================================

    def _set_window_icon(self):
        """Aplica o ícone na janela e na barra de tarefas."""

        # Caminho absoluto — funciona tanto rodando .py quanto dentro do .exe
        base_dir = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        icon_path = os.path.join(base_dir, "Images", "icone-pasta-efe.ico")

        if not os.path.exists(icon_path):
            print(f"[AVISO] Ícone não encontrado em: {icon_path}")
            return

        # 1) iconbitmap — ícone da janela (barra de título)
        try:
            self.iconbitmap(icon_path)
        except Exception as error:
            print(f"[AVISO] iconbitmap falhou: {error}")

        # 2) iconphoto — ícone da barra de tarefas (fallback via Pillow)
        try:
            image = Image.open(icon_path)
            self._icon_photo = ImageTk.PhotoImage(image)
            self.iconphoto(True, self._icon_photo)
        except Exception as error:
            print(f"[AVISO] iconphoto falhou: {error}")

        # 3) Reaplica após o CustomTkinter terminar de montar a janela
        #    (o CTk redefine o ícone padrão em alguns temas)
        self.after(300, lambda: self._reapply_icon(icon_path))

    def _reapply_icon(self, icon_path):
        try:
            self.iconbitmap(icon_path)
        except Exception:
            pass
        if hasattr(self, "_icon_photo"):
            try:
                self.iconphoto(True, self._icon_photo)
            except Exception:
                pass

    def _build_interface(self):

        # Título
        self.title_label = ctk.CTkLabel(
            self,
            text="LoteFacil EFE",
            font=("Arial", 23, "bold"),
            text_color=c.COLORS["title"]
        )

        self.title_label.pack(pady=(12, 8))

        # Frame principal
        self.main_frame = ctk.CTkFrame(
            self,
            fg_color=c.COLORS["frame"],
            border_color=c.COLORS["border"],
            border_width=1,
            corner_radius=10
        )

        self.main_frame.pack(
            fill="both",
            expand=True,
            padx=12,
            pady=(0, 12)
        )

        # Diretório
        self._create_label("DIRETÓRIO DE ORIGEM")

        directory_frame = ctk.CTkFrame(
            self.main_frame,
            fg_color="transparent"
        )

        directory_frame.pack(fill="x", padx=12)

        self.directory_entry = ctk.CTkEntry(
            directory_frame,
            textvariable=self.directory_var,
            height=32,
            fg_color=c.COLORS["label"],
            border_color=c.COLORS["border"],
            text_color=c.COLORS["text"],
            font=("Arial", 10),
            state="readonly"
        )

        self.directory_entry.pack(
            side="left",
            fill="x",
            expand=True
        )

        self.browse_button = ctk.CTkButton(
            directory_frame,
            text="...",
            width=38,
            height=32,
            fg_color=c.COLORS["button"],
            hover_color=c.COLORS["processing"],
            border_color=c.COLORS["border"],
            border_width=1,
            command=self._select_directory
        )

        self.browse_button.pack(side="right", padx=(6, 0))

        # Nome das pastas
        self._create_label("NOME DAS SUBPASTAS")

        self.folder_entry = ctk.CTkEntry(
            self.main_frame,
            textvariable=self.folder_name,
            height=32,
            fg_color=c.COLORS["label"],
            border_color=c.COLORS["border"],
            text_color=c.COLORS["text"],
            font=("Arial", 11)
        )

        self.folder_entry.pack(fill="x", padx=12)

        self.folder_entry.bind(
            "<KeyRelease>",
            lambda event: self._update_clear_button_state()
        )

        # Regra de separação
        self._create_label("MÉTODO DE SEPARAÇÃO")

        self.rule_menu = ctk.CTkOptionMenu(
            self.main_frame,
            variable=self.rule,
            values=list(c.SEPARATION_RULES.keys()),
            height=32,
            fg_color=c.COLORS["label"],
            button_color=c.COLORS["processing"],
            button_hover_color="#991B1B",
            dropdown_fg_color=c.COLORS["frame"],
            dropdown_hover_color=c.COLORS["processing"],
            text_color=c.COLORS["text"],
            font=("Arial", 11),
            command=self._update_options
        )

        self.rule_menu.pack(fill="x", padx=12)

        # Opções dinâmicas
        self.options_frame = ctk.CTkFrame(
            self.main_frame,
            fg_color="transparent"
        )

        self.options_frame.pack(fill="x", padx=12, pady=(8, 0))

        self.option_entry = None
        self.option_unit = None

        self._update_options(self.rule.get())

        # Informações
        self.info_label = ctk.CTkLabel(
            self.main_frame,
            text="0 arquivos encontrados",
            font=("Arial", 12, "bold"),
            text_color=c.COLORS["information"]
        )

        self.info_label.pack(pady=(8, 2))

        # Barra de progresso
        self.progress = ctk.CTkProgressBar(
            self.main_frame,
            height=8,
            progress_color=c.COLORS["processing"],
            fg_color=c.COLORS["label"]
        )

        self.progress.pack(fill="x", padx=12, pady=4)
        self.progress.set(0)

        # Status
        self.status_label = ctk.CTkLabel(
            self.main_frame,
            text="Aguardando operação...",
            font=("Arial", 10),
            text_color=c.COLORS["text"]
        )

        self.status_label.pack(pady=2)

        # ======================================
        # BOTÕES DE AÇÃO
        # ======================================

        self.buttons_frame = ctk.CTkFrame(
            self.main_frame,
            fg_color="transparent"
        )

        self.buttons_frame.pack(
            fill="x",
            padx=12,
            pady=(8, 12)
        )

        # Botão Limpar
        self.clear_button = ctk.CTkButton(
            self.buttons_frame,
            text="Limpar",
            height=38,
            fg_color=c.COLORS["button"],
            hover_color=c.COLORS["border"],
            border_color=c.COLORS["border"],
            border_width=1,
            text_color=c.COLORS["text"],
            font=("Arial", 12, "bold"),
            command=self._clear_form,
            state="disabled"
        )

        self.clear_button.pack(
            side="left",
            fill="x",
            expand=True,
            padx=(0, 5)
        )

        # Botão Separar
        self.separate_button = ctk.CTkButton(
            self.buttons_frame,
            text="Separar",
            height=38,
            fg_color=c.COLORS["processing"],
            hover_color="#991B1B",
            text_color=c.COLORS["title"],
            font=("Arial", 12, "bold"),
            command=self._start_separation
        )

        self.separate_button.pack(
            side="left",
            fill="x",
            expand=True,
            padx=(5, 0)
        )

        self._update_clear_button_state()

    def _create_label(self, text):

        label = ctk.CTkLabel(
            self.main_frame,
            text=text,
            font=("Arial", 10, "bold"),
            text_color=c.COLORS["text"],
            anchor="w"
        )

        label.pack(fill="x", padx=12, pady=(9, 4))

    # ==========================================
    # CONTROLE DO BOTÃO LIMPAR
    # ==========================================

    def _is_default_configuration(self):
        """Verifica se todas as configurações estão no padrão."""

        if self.directory:
            return False

        if self.folder_name.get() != c.DEFAULT_FOLDER_NAME:
            return False

        if self.rule.get() != "Quantidade":
            return False

        if self.size_unit.get() != "MB":
            return False

        if self.date_period.get() != "Mês":
            return False

        if self.option_entry is not None:

            if self.option_entry.get() != "500":
                return False

        return True

    def _update_clear_button_state(self):
        """Atualiza a disponibilidade do botão Limpar."""

        if not hasattr(self, "clear_button"):
            return

        if self.processing:
            self.clear_button.configure(state="disabled")
            return

        is_default = self._is_default_configuration()

        self.clear_button.configure(
            state="disabled" if is_default else "normal"
        )

    # ==========================================
    # LIMPEZA DAS CONFIGURAÇÕES
    # ==========================================

    def _clear_form(self):
        """Restaura todas as configurações para os valores padrão."""

        if self.processing:
            return

        # Diretório
        self.directory = ""
        self.directory_var.set("Nenhum diretório selecionado")

        # Contagem
        self.total_files = 0

        self.info_label.configure(
            text="0 arquivos encontrados"
        )

        # Nome das pastas
        self.folder_name.set(c.DEFAULT_FOLDER_NAME)

        # Método de separação
        self.rule.set("Quantidade")

        # Unidade e período
        self.size_unit.set("MB")
        self.date_period.set("Mês")

        # Reconstrói as opções da regra padrão
        self._update_options("Quantidade")

        # Restaura a quantidade padrão
        if self.option_entry is not None:
            self.option_entry.delete(0, "end")
            self.option_entry.insert(0, "500")

        # Progresso
        self.progress.set(0)

        # Status
        self.status_label.configure(
            text="Aguardando operação..."
        )

        # Atualiza disponibilidade do botão
        self._update_clear_button_state()

    # ==========================================
    # SELEÇÃO DE DIRETÓRIO
    # ==========================================

    def _select_directory(self):

        if self.processing:
            return

        directory = filedialog.askdirectory(
            title="Selecione o diretório dos arquivos",
            initialdir=c.USER_HOME
        )

        if not directory:
            return

        self.directory = directory

        self.directory_var.set(directory)

        self._scan_directory()

        self._update_clear_button_state()

    def _scan_directory(self):

        try:

            self.total_files = sum(
                1
                for entry in os.scandir(self.directory)
                if entry.is_file(follow_symlinks=False)
            )

            self.info_label.configure(
                text=f"{self.total_files:,} arquivos encontrados"
            )

        except OSError as error:

            self.total_files = 0

            self.info_label.configure(
                text="Erro ao acessar diretório"
            )

            messagebox.showerror(
                "Erro",
                str(error),
                parent=self
            )

    # ==========================================
    # OPÇÕES DINÂMICAS
    # ==========================================

    def _update_options(self, selected_rule):

        for widget in self.options_frame.winfo_children():
            widget.destroy()

        self.option_entry = None
        self.option_unit = None

        if selected_rule == "Quantidade":

            self._create_option_label(
                "QUANTIDADE DE ARQUIVOS POR PASTA"
            )

            self.option_entry = self._create_entry("500")

            self.option_entry.bind(
                "<KeyRelease>",
                lambda event: self._update_clear_button_state()
            )

        elif selected_rule == "Tamanho":

            self._create_option_label("TAMANHO MÁXIMO POR PASTA")

            frame = ctk.CTkFrame(
                self.options_frame,
                fg_color="transparent"
            )

            frame.pack(fill="x")

            self.option_entry = ctk.CTkEntry(
                frame,
                placeholder_text="Ex: 2",
                height=32,
                fg_color=c.COLORS["label"],
                border_color=c.COLORS["border"],
                text_color=c.COLORS["text"]
            )

            self.option_entry.pack(
                side="left",
                fill="x",
                expand=True
            )

            self.option_unit = ctk.CTkOptionMenu(
                frame,
                variable=self.size_unit,
                values=["MB", "GB"],
                width=75,
                height=32,
                fg_color=c.COLORS["label"],
                button_color=c.COLORS["processing"],
                button_hover_color="#991B1B",
                command=lambda value: self._update_clear_button_state()
            )

            self.option_unit.pack(side="right", padx=(6, 0))

        elif selected_rule == "Data de criação":

            self._create_option_label("AGRUPAR POR")

            self.option_unit = ctk.CTkOptionMenu(
                self.options_frame,
                variable=self.date_period,
                values=["Mês", "Ano"],
                height=32,
                fg_color=c.COLORS["label"],
                button_color=c.COLORS["processing"],
                button_hover_color="#991B1B",
                command=lambda value: self._update_clear_button_state()
            )

            self.option_unit.pack(fill="x")

        elif selected_rule == "Extensão":

            self._create_option_label(
                "OS ARQUIVOS SERÃO AGRUPADOS POR EXTENSÃO"
            )

        elif selected_rule == "Ordem alfabética":

            self._create_option_label(
                "OS ARQUIVOS SERÃO AGRUPADOS DE A ATÉ Z"
            )

        self._update_clear_button_state()

    def _create_option_label(self, text):

        ctk.CTkLabel(
            self.options_frame,
            text=text,
            font=("Arial", 10, "bold"),
            text_color=c.COLORS["text"],
            anchor="w"
        ).pack(fill="x", pady=(0, 5))

    def _create_entry(self, placeholder):

        entry = ctk.CTkEntry(
            self.options_frame,
            placeholder_text=placeholder,
            height=32,
            fg_color=c.COLORS["label"],
            border_color=c.COLORS["border"],
            text_color=c.COLORS["text"]
        )

        entry.pack(fill="x")

        return entry

    # ==========================================
    # VALIDAÇÃO E EXECUÇÃO
    # ==========================================

    def _get_parameters(self):

        if not self.directory:
            raise ValueError("Selecione um diretório.")

        folder_name = self.folder_name.get().strip()

        if not folder_name:
            raise ValueError("Informe o nome das subpastas.")

        if any(char in folder_name for char in '<>:"/\\|?*'):
            raise ValueError(
                "O nome das subpastas contém caracteres inválidos."
            )

        rule = self.rule.get()

        parameters = {
            "directory": self.directory,
            "folder_name": folder_name,
            "rule": c.SEPARATION_RULES[rule]
        }

        if rule == "Quantidade":

            try:
                quantity = int(self.option_entry.get())
            except (ValueError, AttributeError):
                raise ValueError("Informe uma quantidade válida.")

            if quantity <= 0:
                raise ValueError(
                    "A quantidade deve ser maior que zero."
                )

            parameters["quantity"] = quantity

        elif rule == "Tamanho":

            try:
                size = float(
                    self.option_entry.get().replace(",", ".")
                )
            except (ValueError, AttributeError):
                raise ValueError("Informe um tamanho válido.")

            if size <= 0:
                raise ValueError(
                    "O tamanho deve ser maior que zero."
                )

            parameters["size"] = size
            parameters["unit"] = self.size_unit.get()

        elif rule == "Data de criação":

            parameters["period"] = (
                "month"
                if self.date_period.get() == "Mês"
                else "year"
            )

        return parameters

    def _start_separation(self):

        if self.processing:
            return

        try:
            parameters = self._get_parameters()

        except ValueError as error:

            messagebox.showwarning(
                "Atenção",
                str(error),
                parent=self
            )

            return

        if self.total_files == 0:

            messagebox.showwarning(
                "Atenção",
                "O diretório não contém arquivos para separar.",
                parent=self
            )

            return

        confirm = messagebox.askyesno(
            "Confirmar separação",
            f"Serão movimentados {self.total_files:,} arquivos.\n\n"
            "Deseja continuar?",
            parent=self
        )

        if not confirm:
            return

        self.processing = True

        self.separate_button.configure(
            state="disabled",
            text="Processando..."
        )

        self.clear_button.configure(state="disabled")

        self.browse_button.configure(state="disabled")
        self.rule_menu.configure(state="disabled")
        self.folder_entry.configure(state="disabled")

        if self.option_entry:
            self.option_entry.configure(state="disabled")

        if self.option_unit:
            self.option_unit.configure(state="disabled")

        self.progress.set(0)

        self.status_label.configure(
            text="Iniciando separação..."
        )

        self.on_separate(parameters)

    # ==========================================
    # ATUALIZAÇÕES DA INTERFACE
    # ==========================================

    def update_progress(self, processed, total, filename):

        def update():

            if total:
                self.progress.set(processed / total)

            self.status_label.configure(
                text=f"Processando: {processed:,}/{total:,}"
            )

        self.after(0, update)

    def finish_separation(self, result):

        def finish():

            self.processing = False

            self.separate_button.configure(
                state="normal",
                text="Separar"
            )

            self.browse_button.configure(state="normal")
            self.rule_menu.configure(state="normal")
            self.folder_entry.configure(state="normal")

            if self.option_entry:
                self.option_entry.configure(state="normal")

            if self.option_unit:
                self.option_unit.configure(state="normal")

            self._update_clear_button_state()

            self.progress.set(1)

            self.status_label.configure(
                text="Separação concluída!"
            )

            messagebox.showinfo(
                "Processamento concluído",
                f"Arquivos encontrados: {result['found']}\n"
                f"Arquivos processados: {result['processed']}\n"
                f"Erros: {len(result['errors'])}\n"
                f"Pastas criadas: {result['folders_created']}",
                parent=self
            )

            self._scan_directory()

        self.after(0, finish)

    def show_error(self, error):

        def display():

            self.processing = False

            self.separate_button.configure(
                state="normal",
                text="Separar"
            )

            self.browse_button.configure(state="normal")
            self.rule_menu.configure(state="normal")
            self.folder_entry.configure(state="normal")

            if self.option_entry:
                self.option_entry.configure(state="normal")

            if self.option_unit:
                self.option_unit.configure(state="normal")

            self._update_clear_button_state()

            self.status_label.configure(
                text="Erro durante o processamento."
            )

            messagebox.showerror(
                "Erro",
                str(error),
                parent=self
            )

        self.after(0, display)

    def _on_close(self):

        if self.processing:

            messagebox.showwarning(
                "Processamento em andamento",
                "Aguarde a conclusão da separação antes de fechar.",
                parent=self
            )

            return

        self.destroy()




# ==========================================
# INICIALIZAÇÃO DA APLICAÇÃO
# ==========================================

def start_process(parameters):

    # Importação somente quando solicitado pelo usuário
    from main import start_separation

    start_separation(application, parameters)


if __name__ == "__main__":

    application = LoteFacilApp(
        on_separate=start_process
    )

    application.mainloop()