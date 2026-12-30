import base64
import gzip
import json
import datetime
import xml.etree.ElementTree as ET
import re
from adn_client import ADNRequests
from cert_read import CrossReader


class XML_Read:
    def __init__(self) -> None:
        self.tipo = None
        self.data_emissao = None

    def _get_dict(self):
        requester = ADNRequests(CrossReader())
        xml = requester.request(empresas=["Maira Jungueira Mariano de Oliveira"])
        return xml

    def _load_json(self, test=False, dict=False) -> dict:
        """
        Mantive o parâmetro dict para não mudar muito seu código,
        mas futuramente o ideal é trocar o nome para caminho_json.
        """

        if test:
            if not dict:
                raise ValueError("dict param must be not None in test mode")

            with open(dict, "r", encoding="utf8") as f:
                dados = json.load(f)

            return dados

        dados = self._get_dict()
        return dados

    def data_parse(self, datastr=False, test=False, not_tuple=False):
        """
        Se test=True:
            retorna período fixo de teste.

        Se not_tuple=True:
            converte uma única data/hora da API.

        Senão:
            converte tupla/lista com data inicial e final.
        """

        if test:
            datastr = ("01/05/2026", "31/05/2026")

            return (
                datetime.datetime.strptime(datastr[0], "%d/%m/%Y"),
                datetime.datetime.strptime(datastr[1], "%d/%m/%Y"),
            )

        if not datastr:
            raise ValueError("tem que passar data se nao for modo test")

        if not_tuple:
            return self._parse_data_api(datastr)

        # (menor data, maior data)
        return (
            datetime.datetime.strptime(datastr[0], "%d/%m/%Y"),
            datetime.datetime.strptime(datastr[1], "%d/%m/%Y"),
        )

    def _parse_data_api(self, datastr: str) -> datetime.datetime:
        """
        Trata datas vindas da API, como:
        2026-01-11T05:15:09.757
        2026-01-11T05:15:09
        2026-01-11 05:15:09
        01/05/2026
        """

        datastr = str(datastr).strip()

        formatos = [
            "%Y-%m-%dT%H:%M:%S.%f",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%d %H:%M:%S",
            "%d/%m/%Y %H:%M:%S",
            "%d/%m/%Y",
        ]

        for formato in formatos:
            try:
                return datetime.datetime.strptime(datastr, formato)
            except ValueError:
                pass

        try:
            return datetime.datetime.fromisoformat(datastr)
        except ValueError:
            raise ValueError(f"Formato de data não reconhecido: {datastr}")

    def _get_data_geracao(self, conteudo_nsu):
        """
        Aceita os dois formatos possíveis:

        Formato antigo/lista:
            [
                "ArquivoXml",
                "2026-01-11T05:15:09.757"
            ]

        Formato recomendado/dict:
            {
                "ArquivoXml": "...",
                "DataHoraGeracao": "2026-01-11T05:15:09.757"
            }
        """

        if isinstance(conteudo_nsu, list):
            if len(conteudo_nsu) < 2:
                return None
            return conteudo_nsu[1]

        if isinstance(conteudo_nsu, dict):
            return conteudo_nsu.get("DataHoraGeracao")

        return None

    def _get_xml_valid(self):
        path = r"C:\Users\ti2\Documents\RepositoriosGithub\automacoes_grupoefe\automacoes\Download_Notas_NSE\xml.json"

        dados = self._load_json(test=True, dict=path)

        menor_data, maior_data = self.data_parse(test=True)

        for chave, registro in list(dados.items()):
            for nsu, conteudo_nsu in list(registro.items()):
                if nsu =='CNPJ':
                    continue
                data_geracao = self._get_data_geracao(conteudo_nsu)

                if not data_geracao:
                    print(f"[PULADO] Empresa: {chave} | NSU: {nsu} sem DataHoraGeracao")
                    del dados[chave][nsu]
                    continue

                nsu_data = self.data_parse(
                    not_tuple=True,
                    datastr=data_geracao
                )

                if not menor_data <= nsu_data <= maior_data: #remover se nao tiver no periodo filtrado
                    del dados[chave][nsu]

            if not dados[chave]:
                del dados[chave]

        return dados

    def format_dados(self):
        """
        Função final para usar fora da classe.
        Retorna somente os NSUs dentro do período válido.
        """
        dados = self._get_xml_valid()
        return dados
    
    def get_decode(self):
        encripted_xmls = self.format_dados()
        xd = XML_Decode(encripted_xmls)
        decoded_xmls = xd.decode_per_empresa() # retorna tupla (xml, root)
        return decoded_xmls
    
    def add_type_in_tuple(self):
        decoded_Xmls = self.get_decode()
        for empresa, nsus in list(decoded_Xmls.items()):
            doc = nsus['CNPJ']
            for nsu ,dado in nsus.items():
                if nsu == "CNPJ":
                    continue

                tipo = self.get_type_nse(dado,doc)
                decoded_Xmls[empresa][nsu] = dado + (tipo,)
        return decoded_Xmls


    

    ######## após decode
    def get_type_nse(self, tupla_xml_root, documento):

        doc = re.sub(r"\D", "", str(documento))

        if len(doc) not in (11, 14):
            return "DOCUMENTO_INVALIDO"



        prestador = None
        tomador = None

        for elemento in tupla_xml_root[1].iter():
            tag = elemento.tag.split("}")[-1]

            if tag == "prest":
                for filho in elemento:
                    if filho.tag.split("}")[-1] in ("CPF", "CNPJ"):
                        prestador = re.sub(r"\D", "", filho.text or "")

            if tag == "toma":
                for filho in elemento:
                    if filho.tag.split("}")[-1] in ("CPF", "CNPJ"):
                        tomador = re.sub(r"\D", "", filho.text or "")

        if doc == prestador:
            return "PRESTADOR"

        if doc == tomador:
            return "TOMADOR"

        return "NAO_ENCONTRADO"
    
    def get_filtered_type(self,filtro:str=None):
        TYPEDdecoded_Xmls = self.add_type_in_tuple()
        if not filtro: #nao é pra filtrar por tipo
            return TYPEDdecoded_Xmls


        for empresa, nsus in list(TYPEDdecoded_Xmls.items()):
            for nsu,registro in nsus.items():
                if nsu == 'CNPJ':
                    continue
                if not filtro in registro:
                    del TYPEDdecoded_Xmls[empresa][nsu]

        return TYPEDdecoded_Xmls
    
    def criar_xml(self, xml, local:str=None):
        arquivo = fr"{local}/testexxml.xml"
        if not local:
            arquivo = "testexml.xml"

        with open(arquivo, "w", encoding="utf-8") as saving:
            saving.write(xml)



        

class XML_Decode():
    def __init__(self, xmls:dict):
        self.xmls_na_validade = xmls

    def decode_per_empresa(self):
        decodes = {}
        for empresa, registro, in self.xmls_na_validade.items():
            decodes.setdefault(empresa,{})
            print(f"--- Decodificando dados de: {empresa} ---")
            for nsu in registro:
                if nsu == 'CNPJ':
                    decodes[empresa].setdefault('CNPJ', registro['CNPJ'])
                    continue

                xml_base64 = registro[nsu][0]
                bytes_compactados = base64.b64decode(xml_base64)
                bytes_xml = gzip.decompress(bytes_compactados)
                xml_texto = bytes_xml.decode("utf-8")
                root = ET.fromstring(xml_texto)
                decodes[empresa][nsu] = (xml_texto,root)
            
        return decodes


if __name__ == "__main__":
    xr = XML_Read()
    encripted_xmls = xr.format_dados()
    xd = XML_Decode(encripted_xmls)
    xml_final = xr.get_filtered_type()
    for empresa, registro in xml_final.items():
        for nsu, xmltuple in registro.items():
            if nsu == 'CNPJ':
                continue
            xr.criar_xml(xml=xmltuple[0])


