
import tkinter as tk
from tkinter import filedialog, messagebox
import threading
import main


class InterfacePDF:
    def __init__(self, janela):
        self.janela = janela
        self.janela.title("Divisor de PDFs - Recibos")
        self.janela.geometry("700x350")
        self.janela.resizable(False, False)

        self.caminho_pdf = tk.StringVar()
        self.pasta_saida = tk.StringVar()

        self.montar_tela()

    def montar_tela(self):
        titulo = tk.Label(
            self.janela,
            text="Dividir PDF de Recibos",
            font=("Arial", 18, "bold")
        )
        titulo.pack(pady=20)

        frame_pdf = tk.Frame(self.janela)
        frame_pdf.pack(fill="x", padx=30, pady=10)

        lbl_pdf = tk.Label(
            frame_pdf,
            text="PDF:",
            width=12,
            anchor="w"
        )
        lbl_pdf.pack(side="left")

        entrada_pdf = tk.Entry(
            frame_pdf,
            textvariable=self.caminho_pdf,
            width=60
        )
        entrada_pdf.pack(side="left", padx=5)

        btn_pdf = tk.Button(
            frame_pdf,
            text="Selecionar",
            command=self.selecionar_pdf
        )
        btn_pdf.pack(side="left")

        frame_saida = tk.Frame(self.janela)
        frame_saida.pack(fill="x", padx=30, pady=10)

        lbl_saida = tk.Label(
            frame_saida,
            text="Pasta saída:",
            width=12,
            anchor="w"
        )
        lbl_saida.pack(side="left")

        entrada_saida = tk.Entry(
            frame_saida,
            textvariable=self.pasta_saida,
            width=60
        )
        entrada_saida.pack(side="left", padx=5)

        btn_saida = tk.Button(
            frame_saida,
            text="Selecionar",
            command=self.selecionar_pasta
        )
        btn_saida.pack(side="left")

        self.btn_processar = tk.Button(
            self.janela,
            text="Dividir PDF",
            font=("Arial", 12, "bold"),
            width=20,
            height=2,
            command=self.iniciar_processamento
        )
        self.btn_processar.pack(pady=20)

        self.lbl_status = tk.Label(
            self.janela,
            text="Aguardando seleção do PDF e da pasta de saída.",
            font=("Arial", 10),
            fg="gray"
        )
        self.lbl_status.pack(pady=5)

    def selecionar_pdf(self):
        caminho = filedialog.askopenfilename(
            title="Selecione o PDF",
            filetypes=[
                ("Arquivos PDF", "*.pdf")
            ]
        )

        if caminho:
            self.caminho_pdf.set(caminho)

    def selecionar_pasta(self):
        pasta = filedialog.askdirectory(
            title="Selecione a pasta de saída"
        )

        if pasta:
            self.pasta_saida.set(pasta)

    def iniciar_processamento(self):
        caminho_pdf = self.caminho_pdf.get()
        pasta_saida = self.pasta_saida.get()

        if not caminho_pdf:
            messagebox.showwarning(
                "Atenção",
                "Selecione o PDF que será dividido."
            )
            return

        if not pasta_saida:
            messagebox.showwarning(
                "Atenção",
                "Selecione a pasta de saída."
            )
            return

        self.btn_processar.config(state="disabled")
        self.lbl_status.config(
            text="Processando PDF...",
            fg="blue"
        )

        thread = threading.Thread(
            target=self.processar_pdf,
            args=(caminho_pdf, pasta_saida)
        )
        thread.start()

    def processar_pdf(self, caminho_pdf, pasta_saida):
        try:
            main.CAMINHO_PDF = caminho_pdf
            main.PASTA_SAIDA = pasta_saida

            pdf = main.ler_pdf(main.CAMINHO_PDF)
            lista_pdf_funcionarios = main.criar_lista_paginas(pdf)
            dict_infos_PDFs_funcionarios = main.criar_dict_infos(lista_pdf_funcionarios)
            main.salvar_pdfs(dict_infos_PDFs_funcionarios)

            self.janela.after(0, self.processamento_concluido)

        except Exception as erro:
            mensagem_erro = str(erro)

            self.janela.after(
                0,
                lambda: self.processamento_com_erro(mensagem_erro)
            )

    def processamento_concluido(self):
        self.btn_processar.config(state="normal")
        self.lbl_status.config(
            text="PDF dividido com sucesso!",
            fg="green"
        )

        messagebox.showinfo(
            "Concluído",
            "PDF dividido com sucesso!"
        )

    def processamento_com_erro(self, erro):
        self.btn_processar.config(state="normal")
        self.lbl_status.config(
            text="Erro ao dividir o PDF.",
            fg="red"
        )

        messagebox.showerror(
            "Erro",
            f"Ocorreu um erro ao processar o PDF:\n\n{erro}"
        )


if __name__ == "__main__":
    janela = tk.Tk()
    app = InterfacePDF(janela)
    janela.mainloop()