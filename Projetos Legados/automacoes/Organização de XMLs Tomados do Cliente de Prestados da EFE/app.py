import customtkinter as ctk
from tkinter import filedialog
import threading
from main import ProcessadorNFSe
from datetime import datetime

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

class App(ctk.CTk):

    def __init__(self):
        super().__init__()

        self.title("Processador XML NFSe")
        self.geometry("1000x650")
        self.minsize(900, 600)

        self.processor = ProcessadorNFSe()

        # cores do tema vinho
        self.btn_color = "#5A0F1C"
        self.btn_hover = "#7A1A2B"

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self.criar_frames()
        self.criar_componentes()

        self.aplicar_tema_botoes()

    def criar_frames(self):

        self.frame_config = ctk.CTkFrame(self)
        self.frame_config.grid(row=0, column=0, padx=20, pady=15, sticky="ew")

        self.frame_botoes = ctk.CTkFrame(self)
        self.frame_botoes.grid(row=1, column=0, padx=20, pady=10, sticky="ew")

        self.frame_log = ctk.CTkFrame(self)
        self.frame_log.grid(row=2, column=0, padx=20, pady=10, sticky="nsew")

        self.frame_progress = ctk.CTkFrame(self)
        self.frame_progress.grid(row=3, column=0, padx=20, pady=10, sticky="ew")

    def criar_componentes(self):

        self.frame_config.grid_columnconfigure(1, weight=1)

        self.combo_mes = ctk.CTkComboBox(
            self.frame_config,
            values=[f"{i:02d}" for i in range(1, 13)],
            width=120
        )
        self.combo_mes.grid(row=0, column=0, padx=10, pady=10)

        self.combo_ano = ctk.CTkComboBox(
            self.frame_config,
            values=[str(i) for i in range(2020, 2035)],
            width=120
        )
        self.combo_ano.grid(row=0, column=1, padx=10, pady=10)

        self.btn_planilha = ctk.CTkButton(
            self.frame_config,
            text="Selecionar Planilha",
            command=self.selecionar_planilha,
            width=200
        )
        self.btn_planilha.grid(row=1, column=0, padx=10, pady=10)

        self.btn_xml = ctk.CTkButton(
            self.frame_config,
            text="Selecionar Pasta XML",
            command=self.selecionar_xml,
            width=200
        )
        self.btn_xml.grid(row=1, column=1, padx=10, pady=10)

        self.btn_destino = ctk.CTkButton(
            self.frame_config,
            text="Selecionar Destino",
            command=self.selecionar_destino,
            width=200
        )
        self.btn_destino.grid(row=1, column=2, padx=10, pady=10)

        self.btn_processar = ctk.CTkButton(
            self.frame_botoes,
            text="Processar",
            command=self.iniciar_processamento,
            width=200
        )
        self.btn_processar.grid(row=0, column=0, padx=20, pady=10)

        self.btn_cancelar = ctk.CTkButton(
            self.frame_botoes,
            text="Cancelar",
            command=self.cancelar,
            width=200
        )
        self.btn_cancelar.grid(row=0, column=1, padx=20, pady=10)

        self.btn_tema = ctk.CTkButton(
            self.frame_botoes,
            text="🌙",
            width=60,
            command=self.toggle_theme
        )
        self.btn_tema.grid(row=0, column=2, padx=20, pady=10)

        self.log_box = ctk.CTkTextbox(self.frame_log)
        self.log_box.pack(fill="both", expand=True, padx=10, pady=10)

        self.progress = ctk.CTkProgressBar(self.frame_progress)
        self.progress.grid(row=0, column=0, sticky="ew", padx=20, pady=10)
        self.progress.set(0)

    def aplicar_tema_botoes(self):

        modo = ctk.get_appearance_mode()

        botoes = [
            self.btn_planilha,
            self.btn_xml,
            self.btn_destino,
            self.btn_processar,
            self.btn_cancelar
        ]

        if modo == "Dark":

            for btn in botoes:
                btn.configure(
                    fg_color=self.btn_color,
                    hover_color=self.btn_hover,
                    text_color="white"
                )

        else:

            for btn in botoes:
                btn.configure(
                    fg_color=None,
                    hover_color=None
                )

    def selecionar_planilha(self):
        self.planilha = filedialog.askopenfilename(filetypes=[("Excel", "*.xlsx")])

    def selecionar_xml(self):
        self.pasta_xml = filedialog.askdirectory()

    def selecionar_destino(self):
        self.destino = filedialog.askdirectory()

    def log(self, msg):
        self.log_box.insert("end", msg + "\n")
        self.log_box.see("end")

    def progresso(self, valor):
        self.progress.set(valor)

    def iniciar_processamento(self):

        competencia = f"{self.combo_mes.get()}{self.combo_ano.get()}"

        self.processor.set_callbacks(
            log=self.log,
            progress=self.progresso
        )

        thread = threading.Thread(
            target=self.processor.executar,
            args=(self.pasta_xml, self.planilha, self.destino, competencia),
            daemon=True
        )

        thread.start()

    def cancelar(self):
        self.processor.cancelar()

    def toggle_theme(self):

        modo = ctk.get_appearance_mode()

        if modo == "Dark":
            ctk.set_appearance_mode("light")
            self.btn_tema.configure(text="☀")
        else:
            ctk.set_appearance_mode("dark")
            self.btn_tema.configure(text="🌙")

        self.after(50, self.aplicar_tema_botoes)


if __name__ == "__main__":
    app = App()
    app.mainloop()