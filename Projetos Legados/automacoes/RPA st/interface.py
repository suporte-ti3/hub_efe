"""Interface gráfica do aplicativo instalado pelo launcher de rede."""

from __future__ import annotations

import contextlib
import io
import os
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
import urllib.request
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import robo_econet_cdp_v10


APP_TITLE = "RPA Tributário - Econet"
CDP_URL = "http://127.0.0.1:9222"
TODAS_UFS = "AC,AL,AM,AP,BA,CE,DF,ES,GO,MA,MG,MS,MT,PA,PB,PE,PI,PR,RJ,RN,RO,RR,RS,SC,SE,SP,TO"


def pasta_aplicacao() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def localizar_chrome() -> Path | None:
    candidatos = []
    for variavel in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        base = os.environ.get(variavel)
        if base:
            candidatos.append(Path(base) / "Google/Chrome/Application/chrome.exe")
            candidatos.append(Path(base) / "Microsoft/Edge/Application/msedge.exe")
    return next((p for p in candidatos if p.exists()), None)


def cdp_disponivel() -> bool:
    try:
        with urllib.request.urlopen(f"{CDP_URL}/json/version", timeout=2) as resposta:
            return resposta.status == 200
    except Exception:
        return False


class SaidaFila(io.TextIOBase):
    def __init__(self, fila: queue.Queue[str]):
        self.fila = fila

    def write(self, texto: str) -> int:
        if texto:
            self.fila.put(texto)
        return len(texto)

    def flush(self):
        return None


class Launcher(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("900x680")
        self.minsize(760, 580)
        self.protocol("WM_DELETE_WINDOW", self.fechar)

        self.fila: queue.Queue[str] = queue.Queue()
        self.executando = False
        self.entrada = tk.StringVar()
        self.saida = tk.StringVar()
        self.ufs = tk.StringVar(value="TODOS")
        self.retomar = tk.BooleanVar(value=True)
        self.status = tk.StringVar(value="Pronto")

        self._montar_tela()
        self.after(100, self._consumir_fila)

    def _montar_tela(self):
        principal = ttk.Frame(self, padding=18)
        principal.pack(fill="both", expand=True)
        principal.columnconfigure(1, weight=1)
        principal.rowconfigure(6, weight=1)

        ttk.Label(principal, text=APP_TITLE, font=("Segoe UI", 18, "bold")).grid(
            row=0, column=0, columnspan=3, sticky="w", pady=(0, 16)
        )

        ttk.Label(principal, text="Planilha de entrada:").grid(row=1, column=0, sticky="w", pady=5)
        ttk.Entry(principal, textvariable=self.entrada).grid(row=1, column=1, sticky="ew", padx=8)
        ttk.Button(principal, text="Selecionar...", command=self.escolher_entrada).grid(row=1, column=2)

        ttk.Label(principal, text="Planilha de saída:").grid(row=2, column=0, sticky="w", pady=5)
        ttk.Entry(principal, textvariable=self.saida).grid(row=2, column=1, sticky="ew", padx=8)
        ttk.Button(principal, text="Selecionar...", command=self.escolher_saida).grid(row=2, column=2)

        ttk.Label(principal, text="Estados:").grid(row=3, column=0, sticky="w", pady=5)
        ttk.Entry(principal, textvariable=self.ufs).grid(row=3, column=1, sticky="ew", padx=8)
        ttk.Label(principal, text="TODOS ou SP,RJ,MG").grid(row=3, column=2, sticky="w")

        opcoes = ttk.Frame(principal)
        opcoes.grid(row=4, column=0, columnspan=3, sticky="ew", pady=10)
        ttk.Checkbutton(
            opcoes,
            text="Continuar uma planilha existente sem repetir linhas concluídas",
            variable=self.retomar,
        ).pack(side="left")

        botoes = ttk.Frame(principal)
        botoes.grid(row=5, column=0, columnspan=3, sticky="ew", pady=(0, 10))
        ttk.Button(botoes, text="1. Abrir navegador", command=self.abrir_navegador).pack(side="left")
        self.btn_iniciar = ttk.Button(botoes, text="2. Iniciar automação", command=self.iniciar)
        self.btn_iniciar.pack(side="left", padx=8)
        ttk.Button(botoes, text="Abrir pasta de saída", command=self.abrir_pasta_saida).pack(side="left")

        quadro_log = ttk.LabelFrame(principal, text="Acompanhamento", padding=8)
        quadro_log.grid(row=6, column=0, columnspan=3, sticky="nsew")
        quadro_log.columnconfigure(0, weight=1)
        quadro_log.rowconfigure(0, weight=1)
        self.log = tk.Text(quadro_log, wrap="word", state="disabled", font=("Consolas", 10))
        barra = ttk.Scrollbar(quadro_log, orient="vertical", command=self.log.yview)
        self.log.configure(yscrollcommand=barra.set)
        self.log.grid(row=0, column=0, sticky="nsew")
        barra.grid(row=0, column=1, sticky="ns")

        ttk.Label(principal, textvariable=self.status).grid(
            row=7, column=0, columnspan=3, sticky="w", pady=(8, 0)
        )

    def escolher_entrada(self):
        caminho = filedialog.askopenfilename(
            title="Selecione a planilha com os NCMs",
            filetypes=[("Planilhas Excel", "*.xlsx *.xlsm"), ("Todos os arquivos", "*.*")],
        )
        if caminho:
            self.entrada.set(caminho)
            if not self.saida.get():
                p = Path(caminho)
                self.saida.set(str(p.with_name(f"{p.stem}_resultado.xlsx")))

    def escolher_saida(self):
        caminho = filedialog.asksaveasfilename(
            title="Salvar resultado como",
            defaultextension=".xlsx",
            filetypes=[("Planilha Excel", "*.xlsx")],
        )
        if caminho:
            self.saida.set(caminho)

    def abrir_navegador(self):
        if cdp_disponivel():
            self.status.set("Navegador já está pronto.")
            return
        chrome = localizar_chrome()
        if chrome is None:
            messagebox.showerror(APP_TITLE, "Google Chrome ou Microsoft Edge não foi encontrado.")
            return
        perfil = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "ChromeEconetRobo"
        subprocess.Popen(
            [
                str(chrome),
                "--remote-debugging-port=9222",
                f"--user-data-dir={perfil}",
                "https://www.econeteditora.com.br/",
            ],
            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
        )
        self.status.set("Navegador aberto. Entre na Econet, se necessário.")

    def iniciar(self):
        entrada = Path(self.entrada.get().strip())
        saida_texto = self.saida.get().strip()
        if not entrada.is_file():
            messagebox.showwarning(APP_TITLE, "Selecione uma planilha de entrada válida.")
            return
        if not saida_texto:
            messagebox.showwarning(APP_TITLE, "Escolha onde salvar a planilha de saída.")
            return
        if not cdp_disponivel():
            messagebox.showwarning(
                APP_TITLE,
                "Abra o navegador pelo botão 1 e faça login na Econet antes de iniciar.",
            )
            return

        ufs = self.ufs.get().strip().upper().replace(" ", "")
        if ufs in ("", "TODOS", "TODAS"):
            ufs = TODAS_UFS
        invalidas = [uf for uf in ufs.split(",") if uf not in TODAS_UFS.split(",")]
        if invalidas:
            messagebox.showwarning(APP_TITLE, f"Estados inválidos: {', '.join(invalidas)}")
            return

        self.executando = True
        self.btn_iniciar.configure(state="disabled")
        self.status.set("Automação em execução. Não feche o navegador.")
        argumentos = [
            "robo_econet_cdp_v10.py",
            "--entrada", str(entrada),
            "--saida", str(Path(saida_texto)),
            "--ufs", ufs,
            "--cdp-url", CDP_URL,
            "--debug-dir", str(Path(saida_texto).resolve().parent / "debug_econet"),
        ]
        if self.retomar.get():
            argumentos.append("--retomar")
        threading.Thread(target=self._executar, args=(argumentos,), daemon=True).start()

    def _executar(self, argumentos: list[str]):
        codigo = 0
        try:
            sys.argv = argumentos
            destino = SaidaFila(self.fila)
            with contextlib.redirect_stdout(destino), contextlib.redirect_stderr(destino):
                robo_econet_cdp_v10.main()
        except SystemExit as exc:
            codigo = int(exc.code or 0)
        except Exception as exc:
            codigo = 1
            self.fila.put(f"\n[ERRO GERAL] {type(exc).__name__}: {exc}\n")
        self.fila.put(f"\n__FIM__:{codigo}\n")

    def _consumir_fila(self):
        try:
            while True:
                texto = self.fila.get_nowait()
                if texto.startswith("\n__FIM__:"):
                    codigo = int(texto.strip().split(":", 1)[1])
                    self.executando = False
                    self.btn_iniciar.configure(state="normal")
                    if codigo == 0:
                        self.status.set("Concluído. A planilha de saída foi salva.")
                        messagebox.showinfo(APP_TITLE, "Automação concluída com sucesso.")
                    else:
                        self.status.set("Finalizado com erro. Consulte o acompanhamento.")
                    continue
                self.log.configure(state="normal")
                self.log.insert("end", texto)
                self.log.see("end")
                self.log.configure(state="disabled")
        except queue.Empty:
            pass
        self.after(100, self._consumir_fila)

    def abrir_pasta_saida(self):
        caminho = self.saida.get().strip()
        pasta = Path(caminho).resolve().parent if caminho else pasta_aplicacao()
        pasta.mkdir(parents=True, exist_ok=True)
        os.startfile(pasta)

    def fechar(self):
        if self.executando and not messagebox.askyesno(
            APP_TITLE, "A automação ainda está executando. Deseja fechar mesmo assim?"
        ):
            return
        self.destroy()


if __name__ == "__main__":
    Launcher().mainloop()
