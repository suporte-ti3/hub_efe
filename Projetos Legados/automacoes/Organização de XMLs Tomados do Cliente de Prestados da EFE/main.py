import xml.etree.ElementTree as ET
import pandas as pd
import os
import shutil
import logging
from datetime import datetime

class ProcessadorNFSe:

    def __init__(self):
        self.cancelado = False
        self.moved_files = 0
        self.failed_files = 0

        self.log_callback = None
        self.progress_callback = None
        self.status_callback = None

    def set_callbacks(self, log=None, progress=None, status=None):
        self.log_callback = log
        self.progress_callback = progress
        self.status_callback = status

    def cancelar(self):
        self.cancelado = True

    def log(self, msg):
        logging.info(msg)
        if self.log_callback:
            self.log_callback(msg)

    def extrair_cnpj_xml(self, file_xml):
        tree = ET.parse(file_xml)
        root = tree.getroot()

        ns = {"ns": "http://www.giss.com.br/tipos-v2_04.xsd"}

        elem = root.find(
            ".//ns:TomadorServico/ns:IdentificacaoTomador/ns:CpfCnpj/ns:Cnpj",
            ns
        )

        return elem.text if isinstance(elem, ET.Element) else None

    def aplicar_mascara(self, documento):

        if len(documento) == 14:
            return f"{documento[:2]}.{documento[2:5]}.{documento[5:8]}/{documento[8:12]}-{documento[12:]}"

        if len(documento) == 11:
            return f"{documento[:3]}.{documento[3:6]}.{documento[6:9]}-{documento[9:]}"

        return None

    def buscar_cliente(self, df, documento):

        resultado = df[df["CNPJ/CPF/CEI/CAEPF"].astype(str) == documento]

        if resultado.empty:
            return None

        return {
            "apelido": resultado["Apelido"].iloc[0].strip(),
            "codigo": str(resultado["Código"].iloc[0]).strip()
        }

    def mover_arquivo(self, file_xml, destino, cliente, competencia):

        path_cliente = os.path.join(destino, f"{cliente['codigo']}-{cliente['apelido']}")
        path_comp = os.path.join(path_cliente, competencia)

        os.makedirs(path_comp, exist_ok=True)

        destino_final = os.path.join(path_comp, os.path.basename(file_xml))

        if os.path.exists(destino_final):
            self.log(f"Arquivo já existe: {destino_final}")
            return False

        shutil.move(file_xml, destino_final)

        self.log(f"Movido → {destino_final}")
        return True

    def processar_xml(self, file_xml, df, destino, competencia):

        cnpj = self.extrair_cnpj_xml(file_xml)

        if not cnpj:
            self.log(f"CNPJ não encontrado: {file_xml}")
            return False

        documento = self.aplicar_mascara(cnpj)

        if not documento:
            self.log(f"Documento inválido: {cnpj}")
            return False

        cliente = self.buscar_cliente(df, documento)

        if not cliente:
            self.log(f"Cliente não encontrado: {documento}")
            return False

        return self.mover_arquivo(file_xml, destino, cliente, competencia)

    def executar(self, pasta_xml, planilha, destino, competencia):

        self.cancelado = False
        self.moved_files = 0
        self.failed_files = 0

        inicio = datetime.now()

        nome_relatorio = os.path.join(
            destino,
            f"Relatorio_NFSe_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        )

        logging.basicConfig(
            filename=nome_relatorio,
            level=logging.INFO,
            format="%(asctime)s - %(levelname)s - %(message)s",
            encoding="utf-8"
        )

        df = pd.read_excel(planilha, sheet_name="Empresas", skiprows=4)

        arquivos = [
            f for f in os.listdir(pasta_xml)
            if f.startswith("consulta_xml")
        ]

        total = len(arquivos)

        for i, file in enumerate(arquivos):

            if self.cancelado:
                self.log("Processamento cancelado.")
                break

            caminho = os.path.join(pasta_xml, file)

            if self.processar_xml(caminho, df, destino, competencia):
                self.moved_files += 1
            else:
                self.failed_files += 1

            progresso = (i + 1) / total
            if self.progress_callback:
                self.progress_callback(progresso)

        tempo = (datetime.now() - inicio).total_seconds()

        self.log(f"{self.moved_files} arquivos movidos")
        self.log(f"{self.failed_files} falhas")
        self.log(f"Tempo total: {tempo:.2f}s")