from brazilfiscalreport.danfse import Danfse

from xml_loader import XML_Read, XML_Decode



class PDFPritner():
    def __init__(self, local = None):
        self.local =local
        pass

    def _criar_danfe(self, xml:str):
        dnf = Danfse(xml)
        if not self.local:
            dnf.output("testedanfe2.pdf")
            return
        dnf.output(fr"{self.local}\testedanfe.pdf")
    
    def loop_empresas(self,dict:dict):
        for registro in dict.values():
            for nsu in registro:
                self._criar_danfe(registro[nsu][0])



if __name__ == "__main__":

    xr = XML_Read()
    dados_validos = xr.format_dados()
    decoder = XML_Decode(dados_validos)
    xmls_decodificados = decoder.decode_per_empresa()
    print(xmls_decodificados)


    pp = PDFPritner()
    print('tests')
    pp.loop_empresas(xmls_decodificados)