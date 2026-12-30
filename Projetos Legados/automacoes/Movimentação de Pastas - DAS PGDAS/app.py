# app.py
import customtkinter as ctk
import tkinter as tk
from tkinter import filedialog, messagebox
import sys
import os
import datetime
from main import Process  # Importa a classe Process do main.py

class App(ctk.CTk):
    """
    Classe principal da aplicação - Interface Gráfica
    """
    
    def __init__(self):
        """
        Construtor: inicializa a janela e todos os componentes
        """
        # === CONFIGURAÇÃO DA JANELA PRINCIPAL ===
        super().__init__()
        self.title("Organização de Arquivos DAS-PGDAS")
        self.geometry("450x550")
        self.resizable(False, False)
        self.configure(fg_color="#3b0606")
        
        # === CAMINHO DO ÍCONE ===
        self.icon_path = r"C:\Documentos\EFE\aplicativos_efe\Projetos\RPAs\Movimentação de Pastas - DAS PGDAS\das_pgdas\Ícone-EFE-Contabilidade-v2.ico"
        
        # === DEFINIÇÃO DO ÍCONE ===
        try:
            if os.path.exists(self.icon_path):
                self.iconbitmap(self.icon_path)
            else:
                print(f"⚠️ Ícone não encontrado: {self.icon_path}")
        except Exception as e:
            print(f"⚠️ Erro ao carregar ícone: {e}")
        
        # === CAMINHOS PADRÃO ===
        self.default_df_path = r"Z:\Comum\TI\Automações - Auxiliares\Pastas Clientes"
        self.default_base_path = r"Z:\Tributário_Gestão\ROTINAS AUTOMATICAS"
        
        # === VARIÁVEIS DE ESTADO ===
        self.selected_df_file = None  # Caminho do arquivo Excel de clientes
        self.selected_base_path = None  # Diretório base dos arquivos DAS
        self.log_text = []  # Lista para armazenar logs
        
        # === CRIAÇÃO DOS COMPONENTES ===
        self.create_main_frame()
        self.create_title()
        self.create_animation_bar()
        self.create_competence_entry()
        self.create_file_selection()
        self.create_log_area()
        self.create_buttons()
        
        # === VERIFICA CAMINHOS PADRÃO E PRÉ-SELECIONA SE EXISTIREM ===
        self.check_default_paths()
    
    def check_default_paths(self):
        """
        Verifica se os caminhos padrão existem e pré-seleciona automaticamente
        """
        # Verifica se o arquivo Excel padrão existe
        default_excel = os.path.join(self.default_df_path, "Clientes Ativos.xlsx")
        if os.path.exists(default_excel):
            self.selected_df_file = default_excel
            self.lbl_df.configure(text=os.path.basename(default_excel))
            self.add_log(f"📄 Arquivo padrão encontrado: {os.path.basename(default_excel)}")
        else:
            self.add_log(f"⚠️ Arquivo padrão não encontrado: {default_excel}")
        
        # Verifica se o diretório padrão existe
        if os.path.exists(self.default_base_path):
            self.selected_base_path = self.default_base_path
            self.lbl_base.configure(text=self.default_base_path)
            self.add_log(f"📁 Diretório padrão encontrado: {self.default_base_path}")
        else:
            self.add_log(f"⚠️ Diretório padrão não encontrado: {self.default_base_path}")
    
    def create_main_frame(self):
        """
        Cria o frame principal que contém todos os elementos
        """
        self.main_frame = ctk.CTkFrame(
            self,
            fg_color="transparent",
            border_width=3,
            border_color="#ffffff"
        )
        self.main_frame.pack(
            expand=True,
            fill='both',
            pady=15,
            padx=15
        )
    
    def create_title(self):
        """
        Cria o título da aplicação
        """
        self.title_label = ctk.CTkLabel(
            self.main_frame,
            text="Movimentação DAS-PGDAS",
            text_color="#ffffff",
            font=ctk.CTkFont(family="Verdana", size=20)
        )
        self.title_label.pack(
            side="top",
            anchor="center",
            pady=4
        )
    
    def create_animation_bar(self):
        """
        Cria a barra decorativa
        """
        self.animation_bar = ctk.CTkFrame(
            self.main_frame,
            fg_color="#ffffff",
            height=4
        )
        self.animation_bar.pack(
            side="top",
            fill="x"
        )
    
    def create_competence_entry(self):
        """
        Cria o campo de entrada para a competência
        """
        # Campo de entrada
        self.entry_competence = ctk.CTkEntry(
            self.main_frame,
            height=35,
            fg_color="#747070",
            placeholder_text="Digite a competência dos arquivos aqui [MM/AAAA]:",
            placeholder_text_color="#aaaaaa",
            text_color="#ffffff",
            font=ctk.CTkFont(family="Verdana", size=12)
        )
        self.entry_competence.pack(
            side="top",
            fill="x",
            pady=10,
            padx=18
        )
    
    def create_file_selection(self):
        """
        Cria os botões e labels para seleção de arquivos
        """
        # === SELEÇÃO DO ARQUIVO DE CONSULTA (EXCEL) ===
        self.frame_df = ctk.CTkFrame(
            self.main_frame,
            fg_color="transparent"
        )
        self.frame_df.pack(side="top", fill="x", padx=18, pady=5)
        
        self.btn_select_df = ctk.CTkButton(
            self.frame_df,
            text="Selecionar",
            text_color="#ffffff",
            fg_color="#116b05",
            width=100,
            height=35,
            command=self.select_df_file
        )
        self.btn_select_df.pack(side="left", padx=(0, 10))
        
        # Label SEM fg_color - fundo transparente
        self.lbl_df = ctk.CTkLabel(
            self.frame_df,
            text="Selecione o arquivo de consulta de pastas",
            text_color="#ffffff",
            font=ctk.CTkFont(family="Verdana", size=11)
        )
        self.lbl_df.pack(side="left", fill="x", expand=True)
        
        # === SELEÇÃO DO DIRETÓRIO BASE ===
        self.frame_base = ctk.CTkFrame(
            self.main_frame,
            fg_color="transparent"
        )
        self.frame_base.pack(side="top", fill="x", padx=18, pady=5)
        
        self.btn_select_base = ctk.CTkButton(
            self.frame_base,
            text="Selecionar",
            text_color="#ffffff",
            fg_color="#116b05",
            width=100,
            height=35,
            command=self.select_base_path
        )
        self.btn_select_base.pack(side="left", padx=(0, 10))
        
        # Label SEM fg_color - fundo transparente
        self.lbl_base = ctk.CTkLabel(
            self.frame_base,
            text="Selecione o diretório dos arquivos DAS / Outros",
            text_color="#ffffff",
            font=ctk.CTkFont(family="Verdana", size=11)
        )
        self.lbl_base.pack(side="left", fill="x", expand=True)
    
    def create_log_area(self):
        """
        Cria a área de logs para exibir mensagens do processo
        """
        self.log_frame = ctk.CTkFrame(
            self.main_frame,
            fg_color="#747070",
            border_width=1,
            border_color="#555555"
        )
        self.log_frame.pack(side="top", fill="both", expand=True, padx=18, pady=10)
        
        # Textbox para logs (usando tk.Text para suportar scroll)
        self.log_textbox = tk.Text(
            self.log_frame,
            bg="#747070",
            fg="#ffffff",
            font=("Verdana", 9),
            wrap=tk.WORD,
            height=10,
            width=50
        )
        self.log_textbox.pack(side="left", fill="both", expand=True, padx=5, pady=5)
        
        # Scrollbar
        self.scrollbar = tk.Scrollbar(
            self.log_frame,
            command=self.log_textbox.yview
        )
        self.scrollbar.pack(side="right", fill="y")
        self.log_textbox.config(yscrollcommand=self.scrollbar.set)
        
        # Desabilita edição do textbox
        self.log_textbox.config(state=tk.DISABLED)
    
    def create_buttons(self):
        """
        Cria os botões de executar e limpar
        """
        # Frame para os botões
        self.buttons_frame = ctk.CTkFrame(
            self.main_frame,
            fg_color="transparent"
        )
        self.buttons_frame.pack(side="bottom", pady=15)
        
        # Botão EXECUTAR
        self.btn_run = ctk.CTkButton(
            self.buttons_frame,
            text="EXECUTAR PROCESSO",
            text_color="#ffffff",
            fg_color="#116b05",
            hover_color="#0d4d03",
            width=200,
            height=45,
            font=ctk.CTkFont(family="Verdana", size=14, weight="bold"),
            command=self.run_process
        )
        self.btn_run.pack(side="left", padx=5)
        
        # Botão LIMPAR (vermelho)
        self.btn_clear = ctk.CTkButton(
            self.buttons_frame,
            text="Limpar",
            text_color="#ffffff",
            fg_color="#cc0000",
            hover_color="#990000",
            width=100,
            height=45,
            font=ctk.CTkFont(family="Verdana", size=12, weight="bold"),
            command=self.clear_all
        )
        self.btn_clear.pack(side="left", padx=5)
    
    def select_df_file(self):
        """
        Abre diálogo para selecionar arquivo Excel de clientes
        """
        file_path = filedialog.askopenfilename(
            title="Selecione o arquivo de consulta de pastas (Excel)",
            initialdir=self.default_df_path,  # Diretório inicial padrão
            filetypes=[
                ("Arquivos Excel", "*.xlsx *.xls"),
                ("Todos os arquivos", "*.*")
            ]
        )
        
        if file_path:
            self.selected_df_file = file_path
            # Atualiza o label com o nome do arquivo - SEM mudar cor de fundo
            self.lbl_df.configure(
                text=os.path.basename(file_path)
            )
            self.add_log(f"📄 Arquivo de consulta selecionado: {os.path.basename(file_path)}")
    
    def select_base_path(self):
        """
        Abre diálogo para selecionar diretório base
        """
        folder_path = filedialog.askdirectory(
            title="Selecione o diretório dos arquivos DAS / Outros",
            initialdir=self.default_base_path  # Diretório inicial padrão
        )
        
        if folder_path:
            self.selected_base_path = folder_path
            # Atualiza o label com o caminho - SEM mudar cor de fundo
            self.lbl_base.configure(
                text=folder_path
            )
            self.add_log(f"📁 Diretório selecionado: {folder_path}")
    
    def add_log(self, message):
        """
        Adiciona mensagem ao log
        """
        self.log_textbox.config(state=tk.NORMAL)
        self.log_textbox.insert(tk.END, f"{message}\n")
        self.log_textbox.see(tk.END)  # Auto-scroll para o final
        self.log_textbox.config(state=tk.DISABLED)
        self.update()  # Atualiza a interface
    
    def clear_all(self):
        """
        Limpa todas as seleções e o log
        """
        # Limpa campo de competência
        self.entry_competence.delete(0, tk.END)
        
        # Limpa variáveis de estado
        self.selected_df_file = None
        self.selected_base_path = None
        
        # Restaura textos dos labels
        self.lbl_df.configure(text="Selecione o arquivo de consulta de pastas")
        self.lbl_base.configure(text="Selecione o diretório dos arquivos DAS / Outros")
        
        # Limpa o log
        self.log_textbox.config(state=tk.NORMAL)
        self.log_textbox.delete(1.0, tk.END)
        self.log_textbox.config(state=tk.DISABLED)
        
        # Verifica novamente os caminhos padrão após limpar
        self.check_default_paths()
        
        # Adiciona mensagem de confirmação
        self.add_log("🔄 Campos limpos com sucesso!")
        self.add_log("Preencha novamente para executar o processo.")
    
    def validate_inputs(self):
        """
        Valida se todos os campos obrigatórios estão preenchidos
        Retorna True se válido, False caso contrário
        """
        # Verifica competência
        competence = self.entry_competence.get().strip()
        if not competence:
            messagebox.showerror("Erro", "Por favor, preencha a competência!")
            return False
        
        # Verifica formato da competência (MM/AAAA)
        try:
            month_str, year_str = competence.split("/")
            month = int(month_str)
            year = int(year_str)
            
            if month < 1 or month > 12:
                messagebox.showerror("Erro", "Mês inválido! Use um valor entre 01 e 12.")
                return False
            
            if year < 2000 or year > 2100:
                messagebox.showerror("Erro", "Ano inválido! Use um valor entre 2000 e 2100.")
                return False
        except:
            messagebox.showerror("Erro", "Formato de competência inválido!\nUse o formato MM/AAAA (ex: 08/2026)")
            return False
        
        # Verifica arquivo de consulta
        if not self.selected_df_file:
            messagebox.showerror("Erro", "Por favor, selecione o arquivo de consulta de pastas!")
            return False
        
        # Verifica diretório base
        if not self.selected_base_path:
            messagebox.showerror("Erro", "Por favor, selecione o diretório dos arquivos DAS / Outros!")
            return False
        
        return True
    
    def run_process(self):
        """
        Executa o processo principal de movimentação de arquivos
        """
        # Valida os inputs antes de executar
        if not self.validate_inputs():
            return
        
        try:
            # Extrai competência
            competence = self.entry_competence.get().strip()
            month_str, year_str = competence.split("/")
            month = int(month_str)
            year = int(year_str)
            
            self.add_log("=" * 50)
            self.add_log("🚀 INICIANDO PROCESSO DE MOVIMENTAÇÃO...")
            self.add_log(f"📅 Competência: {competence}")
            self.add_log(f"📄 Arquivo de consulta: {os.path.basename(self.selected_df_file)}")
            self.add_log(f"📁 Diretório base: {self.selected_base_path}")
            self.add_log("=" * 50)
            
            # Cria instância da classe Process com os dados da interface
            process = Process(
                base_path=self.selected_base_path,
                year=year,
                month=month,
                data_file=self.selected_df_file
            )
            
            # Redireciona print para o log
            import io
            class StreamToLog(io.StringIO):
                def __init__(self, app):
                    super().__init__()
                    self.app = app
                
                def write(self, text):
                    if text.strip():
                        self.app.add_log(text.strip())
                
                def flush(self):
                    pass
            
            # Salva o stdout original e redireciona
            old_stdout = sys.stdout
            sys.stdout = StreamToLog(self)
            
            # Executa o processo
            process.run()
            
            # Restaura stdout
            sys.stdout = old_stdout
            
            self.add_log("=" * 50)
            self.add_log("✅ PROCESSO CONCLUÍDO COM SUCESSO!")
            self.add_log("=" * 50)
            
            # Mostra mensagem de sucesso
            messagebox.showinfo(
                "Sucesso",
                "Processo de movimentação concluído com sucesso!\n\nVerifique o log para mais detalhes."
            )
            
        except FileNotFoundError as e:
            self.add_log(f"❌ ERRO: Arquivo não encontrado - {str(e)}")
            messagebox.showerror("Erro", f"Arquivo não encontrado:\n{str(e)}")
        
        except PermissionError as e:
            self.add_log(f"❌ ERRO: Permissão negada - {str(e)}")
            messagebox.showerror("Erro", f"Permissão negada:\n{str(e)}")
        
        except Exception as e:
            self.add_log(f"❌ ERRO INESPERADO: {str(e)}")
            messagebox.showerror(
                "Erro",
                f"Ocorreu um erro durante o processo:\n{str(e)}\n\nVerifique se a planilha Excel contém as colunas:\n- 'Código da Domínio'\n- 'Pasta'"
            )


if __name__ == "__main__":
    """
    Ponto de entrada da aplicação
    """
    app = App()
    app.mainloop()