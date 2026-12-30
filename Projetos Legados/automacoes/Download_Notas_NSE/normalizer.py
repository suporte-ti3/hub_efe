import unicodedata
import re
from cert_collect import Empresas
from keepass import GetterSenhas


PALAVRAS_IRRELEVANTES_PADRAO = {
    'LTDA', 'ME', 'EIRELI', 'SA', 'SS', 'EM', 'EPP', 'DE', 'EMPRESA', 'GRUPO', 'HOLDING',
    'INDUSTRIA', 'COMERCIO', 'SERVICOS', 'CONSORTE', 'CONSORCIO', 'SOLUCOES', 'CONSULTORIA',
    'DA', 'DO', 'DAS', 'DOS', 'ADMINISTRATIVO', 'ADMINISTRATIVOS', 'APOIO', 'ASSESSORIA', 'JUNDIAI',
    'ADMINISTRATIVA', 'ADMINISTRATIVAS', 'EXECUTIVO', 'SPE', 'TECNOLOGIA', 'TRANSPORTE', 'TRANSPORTES',
    'DESCARGA', 'CARGA', 'PARTICIPACOES', 'INSTITUTO', 'EMPREENDIMENTO', 'EMPREENDIMENTOS', 'INFORMATICA',
    'BPO', 'FINANCEIRO', 'FINANCEIRA', 'RH'
}

def normalizar_str(st:str) -> str:
    '''
    Normaliza strings:
        Remove acentos, deixa em maiscula, remove pontuações (?!@#)
        Remove espaços desncessários, remove palavras irrelevantes como LTDA ou S/A
    '''
    st = st.upper().strip()
    st = unicodedata.normalize('NFD',st)
    st = [c for c in st if unicodedata.category(c) != "Mn"]
    st = "".join(c for c in st)
    st = re.sub(r"[^A-Z0-9 ]", " ", st)
    st = re.sub(r"\s+", " ", st).strip()
    st = st.split()
    st = [word for word in st if not word.isdigit() and word not in PALAVRAS_IRRELEVANTES_PADRAO]
    st = " ".join(c for c in st)
    return st


class Normalizer():
    '''
    classe que cruzara base do keepass com pastas a rede
    '''
    def __init__(self, empresas:Empresas, senhas_dict:GetterSenhas) -> None:
        '''
        Inicializa a classe que cruzara base do keepass com pastas a rede
        '''
        self.empresas = empresas
        self.empresas_na_rede = empresas.contador_de_pastas
        self.senhas_dict = senhas_dict.senhas
        self.relacao_empresas = self.normalizar_empresas()
        self.relacao_senhas = self.normaliza_chave_senha()
        self.duplicados = self.verificar_duplicados()
        self.empresas_com_certificado = len(self.relacao_empresas)
        self.clientes_sem_pasta_certificado = len(empresas.clientes_sem_pasta_certificado)


    
    def normalizar_empresas(self) -> list[dict]:
        '''
        Gera relacao de empresas em dict contendo o nome na rede
        e o nome após a normalização
        '''
        relacao_empresas = []
        for empresa in self.empresas.nomes:
            relacao_empresas.append({
                'Nome_empresa_rede':empresa,
                'Nome_empresa_normalizado':normalizar_str(empresa)
                                     })
        return relacao_empresas
    
    def normaliza_chave_senha(self) -> list[dict]:
        '''
        Gera relacao de senhas em dict contendo o nome no keepass
        o nome após a normalização e a senha
        '''
        relacao_senhas = []
        for empresa, senha in self.senhas_dict.items():
            relacao_senhas.append({
                'Nome_keepass':empresa,
                'Nome_keepass_normalizado':normalizar_str(empresa),
                'Senha': senha
            })
        
        return relacao_senhas

    def verificar_duplicados(self) -> list[None] | list[str]:
        '''
        Verifica se, após normalização, houveram empresas que ficaram
        com o mesmo nome, portanto, estão duplicadas!

        Retorna lista vazia se nao houver duplicados.
        '''
        unicos = {}
        duplicados = []
        for normalizacao in self.relacao_empresas:
            if normalizacao['Nome_empresa_normalizado'] not in unicos:
                unicos[normalizacao['Nome_empresa_normalizado']] = None
                continue
            duplicados.append(normalizacao['Nome_empresa_normalizado'])
        return duplicados
    
    def add_cert_list(self,empresa:str) -> list[str] | None:
        '''
        Recebe uma empresa *COM STR NORMALIZADA* e busca
        por sua lista de caminho de certificado.

        Retorna None se não houver!
        '''
        for cliente in self.empresas.caminhos_certificados:
            if normalizar_str(cliente) == empresa:
                return self.empresas.caminhos_certificados[cliente]['Certificados']
            
        return None    
    
    def cross_date_rede_keepass(self) -> tuple[dict[dict], int]:
        '''
        cruza informações vindas do keepass
        com as da rede e monta dict final no formato:

        Nome da rede{
                'Senha':senha,
                'Nome_antigo_keepass':nome_antigo_keepass,
                'Nome_keepass_normalizado': nome_keepass_normalizado,
                'Certificados':lista_de_certificados,
                'Nome_rede_normalizado':nome_rede_normalizado,
                'Empresa_normalizada_duplicada': se a normalização deu o mesmo resultado em mais de uma empresa,
                'Logs':logs de controle
            }
        '''
        duplicator_cont = 0
        final_dict = {}
        for registro_empresa in self.relacao_empresas:
            
            log = []
            nome_rede = registro_empresa['Nome_empresa_rede']
            nome_rede_normalizado = registro_empresa['Nome_empresa_normalizado']
            cert_list = self.add_cert_list(nome_rede_normalizado)

            if not cert_list:
                log.append(f"Arquivos de certificados não encontrados: {cert_list}")

            if nome_rede_normalizado in self.duplicados:
                duplicator_cont += 1
                log.append("Empresa com normalização duplicada".upper())
                

            senha = None
            nome_antigo_keepass = None
            nome_keepass_normalizado = None
            for registro_senha in self.relacao_senhas:
                if registro_senha['Nome_keepass_normalizado'] == registro_empresa['Nome_empresa_normalizado']:
                    senha = registro_senha['Senha']
                    nome_antigo_keepass = registro_senha['Nome_keepass']
                    nome_keepass_normalizado = registro_senha['Nome_keepass_normalizado']   
                    break  
            if not senha or not nome_antigo_keepass or not nome_keepass_normalizado:
                log.append("Empresa/Senha não encontrada no keepass".upper())

            final_dict[nome_rede] = {
                'Senha':senha,
                'Nome_antigo_keepass':nome_antigo_keepass,
                'Nome_keepass_normalizado': nome_keepass_normalizado,
                'Certificados':cert_list,
                'Nome_rede_normalizado':nome_rede_normalizado,
                'Empresa_normalizada_duplicada': nome_rede_normalizado in self.duplicados,
                'Logs':log
            }

        return final_dict, duplicator_cont





if __name__ == '__main__':
    n = Normalizer(empresas=Empresas(), senhas_dict=GetterSenhas())
    r,d = n.cross_date_rede_keepass()
    for chave,item in r.items():
        print(
            f"Senha configurada: {'Sim' if item['Senha'] else 'Não'}\n",
            f"Nome_keepass: {item['Nome_antigo_keepass']}\n",
            f"Nome_normalizado_keepass: {item['Nome_keepass_normalizado']}\n",
            f"Nome_rede: {chave}\n",
            f"Nome_rede_normalizado: {item['Nome_rede_normalizado']}\n",
            f"Empresa_duplicada: {item['Empresa_normalizada_duplicada']}\n",
            f"Certificados: {item['Certificados']}\n",
            f"Logs: {item['Logs']}",
            "="*50
        )
