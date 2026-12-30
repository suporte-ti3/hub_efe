from normalizer import Normalizer
from modulos.certificates import check_certificate
from cert_collect import Empresas
from keepass import GetterSenhas
from cnpj_registry import sincronizar_cadastro_cnpjs
import datetime
import os

class CrossReader():
    def __init__(self) -> None:
        '''
        Inicializa o leitor de certificados coletados através
        do cruzamento de dados do keepass com a rede

        Recebe o dict da função cross_date_rede_keepass da classe Normalizer
        '''
        n = Normalizer(empresas=Empresas(), senhas_dict=GetterSenhas())

        self.dict_from_normalizer, self.empresas_duplicadas = n.cross_date_rede_keepass()
        self.log_dict = {}

        self.certpath_log_dict = {}


        #Metricas do resumo
        self.dict_resumo={}

        self.empresas_com_certificados_validos = 0
        self.empresa_com_um_certificado_lido = 0
        self.empresa_com_nenhum_certificado = 0
        self.empresas_com_2_certificados = 0
        self.errosinesperados_ao_ler_cert = 0
        self.senhas_invalidas = 0
        self.senhas_validas = 0
        self.lista_cert_vazia = 0
        self.lista_cert_nula = 0
        self.empresas_nao_encontradas_no_keepass = 0
        self.empresas_encontradas_no_keepass = 0
        self.clientes_na_rede = n.empresas_na_rede
        self.clientes_com_certificado = n.empresas_com_certificado
        self.clientes_sem_pasta_certificado = n.clientes_sem_pasta_certificado

        # Evita executar dict_for_ui() mais de uma vez na mesma instância.
        # Isso é importante porque a interface e o ADNRequests podem compartilhar
        # o mesmo CrossReader em cache.
        self._dict_for_ui_processado = False

    def verifica_duplicados(self) -> None :
        '''
        Joga para dict de erros as empresas duplicadas
        '''
        for chave, registro in self.dict_from_normalizer.items():
            if 'Empresa com normalização duplicada'.upper() in registro['Logs']:
                self.log_dict[chave] = registro
                continue
    
    def verificar_lista_de_certificados(self) -> None:
        '''
        Joga para dict de erros as empresas sem certificados na lista

        Discrimina via log por: None ou []

        [] = Significa que nao tinha nenhum .pfx na pasta de certificados
        None = Significa que a comparação de nomes de empresa falho na Normalzer.add_cert_list
        '''
        for chave, registro in self.dict_from_normalizer.items():
            if registro['Certificados'] == []:
                self.lista_cert_vazia += 1
                self.log_dict[chave] = registro
                self.log_dict[chave]['Logs'].append('Empresa com lista de certificados vazia')
                continue
            if registro['Certificados'] == None:
                self.lista_cert_nula += 1
                self.log_dict[chave] = registro
                self.log_dict[chave]['Logs'].append('Empresa com lista de certificados nula')
                continue

    def verifica_empresa_encontrada_keepass(self) -> None:
        '''
        Joga para dict de erros as empresas nao achadas no keepass
        '''
        for chave, registro in self.dict_from_normalizer.items():
            if "Empresa/Senha não encontrada no keepass".upper() in registro['Logs']:
                self.empresas_nao_encontradas_no_keepass += 1
                self.log_dict[chave] = registro
                continue
            self.empresas_encontradas_no_keepass += 1

    def designar(self) -> None:
        '''
        Roda as funções que acrescentam no dict de erros
        as empresas que nao vao ser necessarias ser lidas

        Depois disso retira do dict de leitura
        as empresas que estao no dict de erros
        '''
        self.verifica_empresa_encontrada_keepass()
        self.verifica_duplicados()
        self.verificar_lista_de_certificados()
        for registro in list(self.dict_from_normalizer):
            if registro in self.log_dict:
                del self.dict_from_normalizer[registro]

    def ler_certificados(self) -> None:
        '''
        Le certificados usando a senha e adiciona nas empresas
        a chave de falha ou sucesso
        '''
        self.designar()

        for chave, registro in self.dict_from_normalizer.items():
            sucesses = {}
            failures = {}
            for path_certificado in registro['Certificados']:
                data, msg_error = check_certificate(path_certificado, registro['Senha'])
                if not msg_error:
                    sucesses[path_certificado] = data
                    continue
                failures[path_certificado] = msg_error
            self.dict_from_normalizer[chave]['Sucessos'] = sucesses
            self.dict_from_normalizer[chave]['Falhas'] = failures
            if sucesses:
                self.senhas_validas += 1

    def designar_path_invalid_passwords(self) -> None:
        '''
        joga para um dict de log de path os certificados com falha
        '''
        self.ler_certificados()

        for chave, item in self.dict_from_normalizer.items():
            falhas = item.get('Falhas', {})

            for chave2, msg in falhas.items():
                if not msg:
                    continue

                # Garante que existe um dict para essa empresa
                self.certpath_log_dict.setdefault(chave, {})

                if 'Invalid password or PKCS12 data' in msg:
                    self.senhas_invalidas += 1
                    self.certpath_log_dict[chave][chave2] = 'Senha do keepass inválida'
                    continue
                self.errosinesperados_ao_ler_cert += 1    
                self.certpath_log_dict[chave][chave2] = msg
            
    def remove_empresas_sem_certificados(self) -> int:
        '''
        Remove do dict de emrpresas todas as que nenhum 
        certificado conseguiu ser lido
        (remove empresas sem certificados sendo abertos)
        '''

   
        for chave, registro in self.dict_from_normalizer.items():
            if not registro['Certificados']:
                self.empresa_com_nenhum_certificado += 1
                self.log_dict[chave] = registro
                self.log_dict[chave]['Logs'].append('Empresa sem certificados abertos com sucesso')
        for registro in list(self.dict_from_normalizer):
            if registro in self.log_dict:
                del self.dict_from_normalizer[registro]
                continue

         


    def remover_certpaths_invalidos(self) -> None:
        '''
        Remove da chave certificados os que estiverem em falhas
        '''

        self.designar_path_invalid_passwords()

        for chave, registro in self.dict_from_normalizer.items():
            certpaths_com_erro = self.certpath_log_dict.get(chave)

            if not certpaths_com_erro:
                continue

            paths_invalidos = set(certpaths_com_erro.keys())

            certificados_atuais = registro.get("Certificados") or []

            certificados_validos = [
                certificado
                for certificado in certificados_atuais
                if certificado not in paths_invalidos
            ]

            registro["Certificados"] = certificados_validos

        self.remove_empresas_sem_certificados()

 


    def verificar_se_dois_sucesses(self) -> None:
        '''
        Faz a veririficação se houve mais de um sucesso ao
        ler certificados, apenas para fins de log
        '''
        for chave, registro in self.dict_from_normalizer.items():
            if len(registro['Certificados']) > 1:
                self.empresas_com_2_certificados += 1
                # print(f'DOIS SUCESSOS: {chave}')
                continue

            self.empresa_com_um_certificado_lido += 1
        
        # print(f'Qt empresa com nenhum sucesso: {zerosucessos}')
        # print(f'Qt empresa com 2 sucessso: {doissucessos}')
        # print(f'Qt empresa com 1 sucessso: {sucesso}')
    
    def verificar_validade_sucessos(self) -> None:
        '''
        Pega, dentro de todos os certificados lidos com sucesso
        o que tiver a data de modificação mais recente e verifica sua validade
        '''
        self.remover_certpaths_invalidos()
        self.verificar_se_dois_sucesses()

        for chave, registro in self.dict_from_normalizer.items():
            dentro_da_validade = {}
            sucessos = registro['Sucessos']
            mais_recente = max(sucessos, key=os.path.getmtime)
            if sucessos[mais_recente]['Data_Validade'] >= datetime.datetime.now(tz=None):
                dentro_da_validade[mais_recente] = sucessos[mais_recente]
                registro['Certificados_para_uso'] = dentro_da_validade
                continue
            self.certpath_log_dict.setdefault(chave,{})
            self.certpath_log_dict[chave][mais_recente] = 'Certificado fora da data de validade'
            if not dentro_da_validade:
                self.log_dict[chave] = registro
                self.log_dict[chave]['Logs'].append('Empresa sem certificados na validade')
                continue

    #DAQUI PARA BAIXO ESTAO NA ORDEM QUE DEVE RODAR UM OBJETO DESSA CLASSE

    def dict_for_ui(self) -> None:
        '''
        Remove do dict base os certificados antigos/nao validos.

        Esta função é idempotente: se já rodou uma vez nessa instância,
        não processa tudo novamente. Isso evita divergência entre a lista
        exibida na UI e a lista usada no back-end.
        '''
        if self._dict_for_ui_processado:
            return

        # Todas as empresas precisam permanecer disponíveis na interface:
        # certificado próprio agora é apenas o fallback da procuração EFE.
        # A leitura abaixo é deliberadamente isolada por empresa para que uma
        # senha ausente/incorreta não remova o cliente do inventário.
        agora = datetime.datetime.now(tz=None)
        empresas_com_certificado = 0
        for chave, registro in self.dict_from_normalizer.items():
            certificados_validos = {}
            certificados_lidos = {}
            senha = registro.get("Senha")
            certificados = registro.get("Certificados") or []

            if senha:
                for path_certificado in certificados:
                    data, msg_error = check_certificate(path_certificado, senha)
                    if msg_error:
                        self.certpath_log_dict.setdefault(chave, {})[path_certificado] = msg_error
                        continue
                    certificados_lidos[path_certificado] = data
                    if data.get("Data_Validade") >= agora:
                        certificados_validos[path_certificado] = data
                    else:
                        self.certpath_log_dict.setdefault(chave, {})[path_certificado] = (
                            "Certificado fora da data de validade"
                        )

            # Mantém somente o certificado válido mais recentemente alterado,
            # reproduzindo a escolha anterior sem excluir a empresa.
            if certificados_validos:
                mais_recente = max(certificados_validos, key=os.path.getmtime)
                registro["Certificados_para_uso"] = {
                    mais_recente: certificados_validos[mais_recente]
                }
                empresas_com_certificado += 1
            else:
                registro["Certificados_para_uso"] = {}

            # Mesmo vencido, um certificado que abriu corretamente continua
            # sendo uma fonte confiável para identificar o CNPJ do cliente.
            # Ele nunca será usado na conexão, apenas no cnpjConsulta da EFE.
            registro["Certificados_lidos"] = certificados_lidos
            cnpjs_lidos = []
            for info in certificados_lidos.values():
                candidatos = [info.get("Cnpj"), *(info.get("Documentos") or [])]
                for candidato in candidatos:
                    digitos = "".join(
                        caractere for caractere in str(candidato or "") if caractere.isdigit()
                    )
                    if len(digitos) == 14 and digitos not in cnpjs_lidos:
                        cnpjs_lidos.append(digitos)
            if cnpjs_lidos:
                registro["CnpjConsulta"] = cnpjs_lidos[0]

        # Persiste os CNPJs encontrados nos certificados e aplica os valores
        # preenchidos manualmente pelos usuários para empresas sem certificado.
        self.caminho_cadastro_cnpjs, cnpjs_cadastrados = sincronizar_cadastro_cnpjs(
            self.dict_from_normalizer
        )
        for nome, cnpj in cnpjs_cadastrados.items():
            registro = self.dict_from_normalizer.get(nome)
            if registro is not None and not registro.get("CnpjConsulta"):
                registro["CnpjConsulta"] = cnpj

        self.empresas_com_certificados_validos = empresas_com_certificado
        self._dict_for_ui_processado = True

    def gerar_resumo(self, printar:bool=False) -> None:
        '''
        Gera dict de estatisitica de todo o processo, para identificar falhas e bugs
        '''
        self.dict_resumo['Empresas com certificados dentro da validade'] = self.empresas_com_certificados_validos
        self.dict_resumo['Empresas com senha funcionando para ao menos um certificado'] = self.empresa_com_um_certificado_lido
        self.dict_resumo['Empresa com senha nao funcionando para nenhum certificado'] = self.empresa_com_nenhum_certificado
        self.dict_resumo['Empresa com senha funcionando para dois certificados'] = self.empresas_com_2_certificados
        self.dict_resumo['Erros ao usar a senha que nao foram de senha incorreta'] = self.errosinesperados_ao_ler_cert
        self.dict_resumo['Senhas incorretas'] = self.senhas_invalidas
        self.dict_resumo['Senhas corretas'] = self.senhas_validas
        self.dict_resumo['Empresas sem certificado na pasta CERTIFICADOS'] = self.lista_cert_vazia
        self.dict_resumo['Empresas com erro de comparação ao adicionar a lista de certificado'] = self.lista_cert_nula
        self.dict_resumo['Empresas com certificado nao encontradas após normalização'] = self.empresas_nao_encontradas_no_keepass
        self.dict_resumo['Empresas com certificado encontradas após normalização'] = self.empresas_encontradas_no_keepass
        self.dict_resumo['Empresas com certificado duplicadas após normalização'] = self.empresas_duplicadas
        self.dict_resumo['Total de clientes na rede'] = self.clientes_na_rede
        self.dict_resumo['Total de clientes na rede com pasta certificado'] = self.clientes_com_certificado
        self.dict_resumo['Total de clientes na rede sem pasta certificado'] = self.clientes_sem_pasta_certificado
        if printar:
            for chave, valor in self.dict_resumo.items():
                print(f'{chave.upper()}: {valor}')


            
if __name__ == '__main__':
    CR = CrossReader()
    CR.dict_for_ui()
    CR.gerar_resumo()

    for chave in CR.dict_from_normalizer:
        print(chave)

    CR.dict_from_normalizer = sorted(CR.dict_from_normalizer)
    print('*****************************************************'*3)
    for chave in CR.dict_from_normalizer:
        print(chave)

    # for n, (chave, registro) in enumerate(CR.dict_from_normalizer.items()):
    #     if n == 0:
    #         print(f'{chave}: {registro}')
