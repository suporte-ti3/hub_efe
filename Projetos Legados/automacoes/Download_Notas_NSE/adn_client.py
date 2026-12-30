# IMPORTS
import time
import random
import requests_pkcs12 as pk
from requests.exceptions import Timeout, SSLError, ConnectionError, RequestException
import json
import os
from types import SimpleNamespace
from typing import Any

from cert_read import CrossReader
from nsu_controller import ultimo_nsu_consultado



# CONFIG
BASE_URL_PRODUCAO = "https://adn.nfse.gov.br"
TIMEOUT = (15, 120)
CHAVES_METADATA = {
    "CNPJ", "CPF", "DOCUMENTOS", "CERT_INFO", "ORIGEM_CONSULTA", "__meta__"
}

def _somente_digitos(valor):
    return "".join(c for c in str(valor or "") if c.isdigit())


def cnpj_da_empresa(nome_empresa: str, registro: dict[str, Any]) -> str | None:
    """Obtém o CNPJ-alvo exclusivamente do cadastro ou de certificado."""

    cadastrado = _somente_digitos(registro.get("CnpjConsulta"))
    if len(cadastrado) == 14:
        return cadastrado

    for cert_info in (registro.get("Certificados_para_uso") or {}).values():
        cnpj = _somente_digitos(cert_info.get("Cnpj"))
        if len(cnpj) == 14:
            return cnpj
    for cert_info in (registro.get("Certificados_lidos") or {}).values():
        cnpj = _somente_digitos(cert_info.get("Cnpj"))
        if len(cnpj) == 14:
            return cnpj
    return None


def _documentos_do_certificado(cert_info):
    """
    Retorna todos os documentos úteis do certificado, sem máscara.

    Importante para certificados PF A1 que trazem CPF no CN e CNPJ em OU.
    Exemplo real:
    CPF no CN: 27375585814
    CNPJ em OU: 36005556000118
    """
    documentos = []

    for doc in cert_info.get("Documentos", []) or []:
        doc = _somente_digitos(doc)
        if len(doc) in (11, 14) and doc not in documentos:
            documentos.append(doc)

    for chave in ("Cpf", "Cnpj", "DocumentoPrincipal"):
        doc = _somente_digitos(cert_info.get(chave))
        if len(doc) in (11, 14) and doc not in documentos:
            documentos.append(doc)

    return documentos


class ADNRequests():
    def __init__(self, cr:CrossReader) -> None:
        '''
        Inicia classe de request do ADN.

        Observação crítica:
        O CrossReader pode vir da interface já preparado com dict_for_ui().
        Portanto, não devemos reprocessar a mesma instância sem necessidade,
        porque isso pode mudar/remover registros e causar divergência entre
        empresa selecionada na tela e empresa consultada.
        '''
        self.cr = cr
        if not getattr(self.cr, "_dict_for_ui_processado", False):
            self.cr.dict_for_ui()
    
    def _retryrequest(self, url, params, path, senha, max_tentativas=3):
        '''
        Define lógfica de retry dos requeste para responses: 429 e 5**
        '''
        for tentativa in range(1, max_tentativas + 1):
            try:
                espera = tentativa * 7 + random.uniform(0,3)

                response = pk.get(
                    url,
                    params=params,
                    pkcs12_filename=path,
                    pkcs12_password=senha,
                    timeout=TIMEOUT,
                    verify=True,
                )

                if response.status_code in (429, 500, 502, 503, 504):
                    print(f"Status {response.status_code} na tentativa {tentativa}/{max_tentativas}")

                    if tentativa == max_tentativas:
                        return response

                    retry_after = response.headers.get("Retry-After")

                    if retry_after and retry_after.isdigit():
                        espera = int(retry_after)

                    print(f"Aguardando {espera:.1f}s antes de tentar de novo...")
                    time.sleep(espera)
                    continue

                return response

            except Timeout as e:
                print(f"Timeout na tentativa {tentativa}/{max_tentativas}:")
                print(e)

                if tentativa == max_tentativas:
                    raise

                print(f"Aguardando {espera:.1f}s antes de tentar de novo...")
                time.sleep(espera)

            except ConnectionError as e:
                print(f"Erro de conexão na tentativa {tentativa}/{max_tentativas}:")
                print(e)

                if tentativa == max_tentativas:
                    raise

                print(f"Aguardando {espera:.1f}s antes de tentar de novo...")
                time.sleep(espera)

            except SSLError:
                raise

            except RequestException:
                raise

    @staticmethod
    def _document_count(registros: dict[str, Any]) -> int:
        return sum(1 for key in registros if key not in CHAVES_METADATA)

    @classmethod
    def _finish_company(
        cls,
        registros: dict[str, Any],
        *,
        message: str,
        last_nsu: Any,
        error_code: str | None = None,
        http_status: int | None = None,
    ) -> None:
        document_count = cls._document_count(registros)
        if error_code:
            status = "parcial" if document_count else "falha"
        else:
            status = "sucesso" if document_count else "sem_dados"

        registros["__meta__"] = {
            "status": status,
            "mensagem": message,
            "codigo": error_code,
            "http_status": http_status,
            "documentos_recebidos": document_count,
            "ultimo_nsu": str(last_nsu),
        }

    def _request_single_pass(self, empresas: list[str] | None = None) -> dict[str, dict[str, Any]]:
        """Consulta as empresas e retorna documentos com estado por empresa.

        Cada empresa sempre recebe ``__meta__`` com um dos estados ``sucesso``,
        ``sem_dados``, ``parcial`` ou ``falha``. Assim, o backend não confunde
        uma falha operacional com uma consulta válida sem documentos.
        """

        empresas_list = list(self.cr.dict_from_normalizer)
        if empresas:
            empresas_list = empresas

        merge_lote_dict: dict[str, dict[str, Any]] = {}

        for chave, registro in self.cr.dict_from_normalizer.items():
            if chave not in empresas_list:
                continue

            registros_empresa = merge_lote_dict.setdefault(chave, {})
            certificados = registro.get("Certificados_para_uso", {})
            cnpj_alvo = _somente_digitos(registro.get("CnpjConsulta")) or None
            if cnpj_alvo:
                registros_empresa["CNPJ"] = cnpj_alvo
                registros_empresa["DOCUMENTOS"] = [cnpj_alvo]
            registros_empresa["ORIGEM_CONSULTA"] = registro.get(
                "OrigemConsulta", "CERTIFICADO_PROPRIO"
            )

            if not certificados:
                message = "Empresa sem certificado disponível para uso."
                print(f"[FALHA] {chave}: {message}")
                self._finish_company(
                    registros_empresa,
                    message=message,
                    last_nsu=0,
                    error_code="SEM_CERTIFICADO",
                )
                continue

            path = next(iter(certificados))
            cert_info = certificados[path]
            cnpj_certificado = _somente_digitos(cert_info.get("Cnpj")) or None
            cnpj = _somente_digitos(registro.get("CnpjConsulta")) or cnpj_certificado
            cpf = _somente_digitos(cert_info.get("Cpf")) or None
            documentos_certificado = [cnpj] if cnpj else _documentos_do_certificado(cert_info)
            senha = registro.get("Senha")
            origem_consulta = registro.get("OrigemConsulta", "CERTIFICADO_PROPRIO")

            registros_empresa["CNPJ"] = cnpj
            registros_empresa["CPF"] = cpf
            registros_empresa["DOCUMENTOS"] = documentos_certificado
            registros_empresa["ORIGEM_CONSULTA"] = origem_consulta

            if not documentos_certificado:
                message = "Certificado sem CPF/CNPJ válido para comparação."
                print(f"[FALHA] {chave}: {message}")
                self._finish_company(
                    registros_empresa,
                    message=message,
                    last_nsu=0,
                    error_code="SEM_DOCUMENTO_CERTIFICADO",
                )
                continue

            if not senha:
                message = "Senha do certificado não encontrada."
                print(f"[FALHA] {chave}: {message}")
                self._finish_company(
                    registros_empresa,
                    message=message,
                    last_nsu=0,
                    error_code="SEM_SENHA",
                )
                continue

            print("=" * 80)
            print(f"Empresa: {chave}")
            print(f"CPF certificado: {cpf or '-'}")
            print(f"CNPJ consultado: {cnpj or '-'}")
            print(f"CNPJ certificado: {cnpj_certificado or '-'}")
            print(f"Documentos para comparação: {', '.join(documentos_certificado)}")
            print(f"Certificado: {path}")

            nsu_atual = ultimo_nsu_consultado(chave)
            consultas_empresa = 0
            max_consultas_empresa = 1000
            error_code: str | None = None
            final_message = "Sincronização concluída."
            http_status: int | None = None

            while True:
                consultas_empresa += 1
                if consultas_empresa > max_consultas_empresa:
                    error_code = "LIMITE_CONSULTAS"
                    final_message = (
                        f"Limite de {max_consultas_empresa} consultas atingido; "
                        "a sincronização foi interrompida por segurança."
                    )
                    print(f"[FALHA] {chave}: {final_message}")
                    break

                url = f"{BASE_URL_PRODUCAO}/contribuintes/DFe/{nsu_atual}"
                params = {
                    "lote": "true",
                    "cnpjConsulta": cnpj,
                }
                try:
                    response = self._retryrequest(
                        url=url,
                        params=params,
                        path=path,
                        senha=senha,
                        max_tentativas=3,
                    )
                except Timeout as error:
                    error_code = "TIMEOUT"
                    final_message = f"Timeout após as tentativas configuradas: {error}"
                    print(f"[FALHA] {chave}: {final_message}")
                    break
                except SSLError as error:
                    error_code = "SSL"
                    final_message = f"Falha SSL/TLS ou de certificado: {error}"
                    print(f"[FALHA] {chave}: {final_message}")
                    break
                except ConnectionError as error:
                    error_code = "CONEXAO"
                    final_message = f"Falha de conexão com a API: {error}"
                    print(f"[FALHA] {chave}: {final_message}")
                    break
                except RequestException as error:
                    error_code = "REQUISICAO_HTTP"
                    final_message = f"Falha HTTP ao consultar a API: {error}"
                    print(f"[FALHA] {chave}: {final_message}")
                    break
                except Exception as error:
                    error_code = "ERRO_INESPERADO"
                    final_message = f"Erro inesperado durante a consulta: {error}"
                    print(f"[FALHA] {chave}: {final_message}")
                    break

                if response is None:
                    error_code = "SEM_RESPOSTA"
                    final_message = "A camada HTTP não retornou uma resposta."
                    print(f"[FALHA] {chave}: {final_message}")
                    break

                http_status = response.status_code
                print("-" * 80)
                print("URL final:", response.url)
                print("Status:", http_status)
                print("NSU consultado:", nsu_atual)

                try:
                    data = response.json()
                except ValueError:
                    if http_status == 429:
                        error_code = "HTTP_429"
                        final_message = (
                            "Limite de requisições excedido mesmo após as tentativas."
                        )
                    elif http_status in (500, 502, 503, 504):
                        error_code = f"HTTP_{http_status}"
                        final_message = (
                            "Erro temporário do servidor mesmo após as tentativas."
                        )
                    elif http_status in (401, 403):
                        error_code = f"HTTP_{http_status}"
                        final_message = (
                            "Falha de autorização; verifique certificado, CNPJ base "
                            "e procuração."
                        )
                    else:
                        error_code = "RESPOSTA_INVALIDA"
                        final_message = (
                            f"A API retornou HTTP {http_status}, mas o conteúdo não é "
                            "JSON válido."
                        )
                    print(f"[FALHA] {chave}: {final_message}")
                    break

                if not isinstance(data, dict):
                    error_code = "RESPOSTA_INVALIDA"
                    final_message = "A API retornou JSON em formato inesperado."
                    print(f"[FALHA] {chave}: {final_message}")
                    break

                status_processamento = data.get("StatusProcessamento")
                errors = data.get("Erros") or []
                first_error = errors[0] if isinstance(errors, list) and errors else {}
                codigo_erro = first_error.get("Codigo") if isinstance(first_error, dict) else None
                descricao_erro = None
                if isinstance(first_error, dict):
                    descricao_erro = next(
                        (
                            str(first_error.get(chave_erro)).strip()
                            for chave_erro in ("Descricao", "Mensagem", "Description", "Message")
                            if first_error.get(chave_erro)
                        ),
                        None,
                    )
                detalhe_api = " - ".join(
                    detalhe for detalhe in (str(codigo_erro or "").strip(), descricao_erro) if detalhe
                )

                if http_status == 200:
                    lote = data.get("LoteDFe", [])
                    if not lote:
                        if errors:
                            error_code = (
                                f"API_{codigo_erro}" if codigo_erro else "ERRO_APLICACAO_API"
                            )
                            final_message = (
                                "A API retornou HTTP 200 sem lote e informou erro de "
                                "processamento."
                            )
                            if detalhe_api:
                                final_message += f" Detalhe: {detalhe_api}."
                            print(f"[FALHA] {chave}: {final_message}")
                            break

                        final_message = (
                            "Sincronização concluída; a API retornou lote vazio."
                        )
                        print(final_message)
                        break
                    if not isinstance(lote, list):
                        error_code = "LOTE_INVALIDO"
                        final_message = "A API retornou LoteDFe em formato inválido."
                        print(f"[FALHA] {chave}: {final_message}")
                        break

                    nsus_recebidos: list[Any] = []
                    for nfe in lote:
                        if not isinstance(nfe, dict) or any(
                            key not in nfe for key in ("NSU", "ArquivoXml", "DataHoraGeracao")
                        ):
                            error_code = "LOTE_INVALIDO"
                            final_message = "A API retornou um documento incompleto no lote."
                            print(f"[FALHA] {chave}: {final_message}")
                            break

                        nsu_documento = nfe["NSU"]
                        nsus_recebidos.append(nsu_documento)
                        registros_empresa[str(nsu_documento)] = {
                            "ArquivoXml": nfe["ArquivoXml"],
                            "DataHoraGeracao": nfe["DataHoraGeracao"],
                            "Cpf": cpf,
                            "Cnpj": cnpj,
                            "DocumentosComparacao": documentos_certificado,
                            "CnpjConsultaEnviado": cnpj,
                            "ConsultaSemCnpjConsulta": False,
                            "CertificadoUsado": path,
                            "OrigemConsulta": origem_consulta,
                        }

                    if error_code:
                        break

                    try:
                        maior_nsu = max(nsus_recebidos, key=lambda value: int(value))
                    except (TypeError, ValueError):
                        maior_nsu = nsus_recebidos[-1]

                    print(f"Quantidade documentos: {len(lote)}")
                    print(f"(ÚLTIMA CONSULTA) Maior NSU: {nsu_atual}")
                    print(f"(ESSA CONSULTA) Primeiro NSU recebido: {nsus_recebidos[0]}")
                    print(f"(ESSA CONSULTA) Maior NSU recebido: {maior_nsu}")

                    if str(maior_nsu) == str(nsu_atual):
                        error_code = "NSU_SEM_AVANCO"
                        final_message = (
                            "A API repetiu o NSU consultado; a sincronização foi "
                            "interrompida para evitar loop."
                        )
                        print(f"[FALHA] {chave}: {final_message}")
                        break

                    nsu_atual = maior_nsu
                    time.sleep(random.uniform(1, 2))
                    continue

                if http_status == 404 and (
                    status_processamento == "NENHUM_DOCUMENTO_LOCALIZADO"
                    or codigo_erro == "E2220"
                ):
                    final_message = "Sincronização concluída; nenhum novo documento localizado."
                    print(final_message)
                    print("Último NSU processado:", nsu_atual)
                    break

                if http_status == 400 and codigo_erro == "E2242":
                    error_code = "HTTP_400_E2242"
                    final_message = (
                        "A API rejeitou a consulta sem cnpjConsulta; verifique o "
                        "certificado, a autorização e o retorno do ADN."
                    )
                elif http_status == 429:
                    error_code = "HTTP_429"
                    final_message = "Limite de requisições excedido mesmo após as tentativas."
                elif http_status in (401, 403):
                    error_code = f"HTTP_{http_status}"
                    final_message = (
                        "Falha de autorização; verifique certificado, CNPJ base e procuração."
                    )
                elif http_status in (500, 502, 503, 504):
                    error_code = f"HTTP_{http_status}"
                    final_message = "Erro temporário do servidor mesmo após as tentativas."
                else:
                    error_code = f"HTTP_{http_status}"
                    final_message = f"Resposta HTTP {http_status} não tratada como sucesso."

                if detalhe_api and detalhe_api not in final_message:
                    final_message += f" Detalhe da API: {detalhe_api}."

                print(f"[FALHA] {chave}: {final_message}")
                break

            self._finish_company(
                registros_empresa,
                message=final_message,
                last_nsu=nsu_atual,
                error_code=error_code,
                http_status=http_status,
            )

        return merge_lote_dict

    def _credencial_efe(self) -> tuple[str, str, dict[str, Any]] | None:
        path_configurado = str(os.getenv("EFE_CERTIFICATE_PATH") or "").strip()
        senha_configurada = os.getenv("EFE_CERTIFICATE_PASSWORD")
        if path_configurado and senha_configurada:
            return path_configurado, senha_configurada, {}

        nome_configurado = str(os.getenv("EFE_COMPANY_NAME") or "EFE CONTABILIDADE")
        termos = [termo for termo in nome_configurado.upper().split() if termo]
        for nome, registro in self.cr.dict_from_normalizer.items():
            if not all(termo in nome.upper() for termo in termos):
                continue
            certificados = registro.get("Certificados_para_uso") or {}
            senha = registro.get("Senha")
            if certificados and senha:
                path = next(iter(certificados))
                return path, senha, certificados[path]
        return None

    @staticmethod
    def _reader_temporario(registros: dict[str, dict[str, Any]]) -> SimpleNamespace:
        return SimpleNamespace(
            dict_from_normalizer=registros,
            _dict_for_ui_processado=True,
        )

    def _executar_passagem(
        self, nome: str, registro: dict[str, Any]
    ) -> dict[str, Any]:
        """Executa uma tentativa preservando a instância (e seus adaptadores HTTP)."""

        leitor_original = self.cr
        try:
            self.cr = self._reader_temporario({nome: registro})
            return self._request_single_pass([nome]).get(nome, {})
        finally:
            self.cr = leitor_original

    def request(self, empresas: list[str] | None = None) -> dict[str, dict[str, Any]]:
        """Tenta procuração EFE primeiro e certificado próprio como fallback."""

        nomes = empresas or list(self.cr.dict_from_normalizer)
        credencial_efe = self._credencial_efe()
        resultado: dict[str, dict[str, Any]] = {}

        for nome in nomes:
            registro_original = self.cr.dict_from_normalizer.get(nome, {})
            cnpj_alvo = cnpj_da_empresa(nome, registro_original)
            tentativa_procuracao: dict[str, Any] = {
                "realizada": False,
                "status": "nao_realizada",
                "mensagem": None,
            }

            if not cnpj_alvo:
                mensagem = "CNPJ não localizado. Preencha o cadastro de CNPJs."
                resultado[nome] = {
                    "__meta__": {
                        "status": "falha",
                        "mensagem": mensagem,
                        "codigo": "CNPJ_NAO_LOCALIZADO",
                        "http_status": None,
                        "documentos_recebidos": 0,
                        "ultimo_nsu": None,
                        "origem_consulta": "NAO_CONSULTADA",
                        "tentativa_procuracao": {
                            **tentativa_procuracao,
                            "mensagem": mensagem,
                        },
                    }
                }
                print(f"[FALHA] {nome}: {mensagem}")
                continue

            if credencial_efe:
                path_efe, senha_efe, info_efe = credencial_efe
                registro_efe = dict(registro_original)
                registro_efe.update(
                    {
                        "Certificados_para_uso": {path_efe: info_efe},
                        "Senha": senha_efe,
                        "CnpjConsulta": cnpj_alvo,
                        "OrigemConsulta": "PROCURACAO_EFE",
                    }
                )
                por_procuracao = self._executar_passagem(nome, registro_efe)
                meta_procuracao = por_procuracao.get("__meta__", {})
                tentativa_procuracao = {
                    "realizada": True,
                    "status": meta_procuracao.get("status"),
                    "mensagem": meta_procuracao.get("mensagem"),
                    "codigo": meta_procuracao.get("codigo"),
                }
                if meta_procuracao.get("status") != "falha":
                    meta_procuracao["origem_consulta"] = "PROCURACAO_EFE"
                    meta_procuracao["tentativa_procuracao"] = tentativa_procuracao
                    resultado[nome] = por_procuracao
                    continue
            else:
                tentativa_procuracao["mensagem"] = "Certificado da EFE não configurado ou indisponível."

            # Apenas empresas cuja procuração falhou chegam ao certificado próprio.
            registro_proprio = dict(registro_original)
            registro_proprio["CnpjConsulta"] = cnpj_alvo
            registro_proprio["OrigemConsulta"] = "CERTIFICADO_PROPRIO"
            por_certificado = self._executar_passagem(nome, registro_proprio)
            meta_final = por_certificado.setdefault("__meta__", {})
            if cnpj_alvo:
                por_certificado.setdefault("CNPJ", cnpj_alvo)
                por_certificado.setdefault("DOCUMENTOS", [cnpj_alvo])
            meta_final["origem_consulta"] = (
                "CERTIFICADO_PROPRIO"
                if meta_final.get("status") != "falha"
                else "NAO_CONSULTADA"
            )
            meta_final["tentativa_procuracao"] = tentativa_procuracao
            resultado[nome] = por_certificado

        return resultado

if __name__ == "__main__":
    requester = ADNRequests(CrossReader())
    xmls = requester.request(empresas=['Maira Jungueira Mariano de Oliveira'])
    
    with open('xml.json', 'w', encoding='utf-8') as arquivo:
        json.dump(xmls, arquivo, indent=4, ensure_ascii=False) #SAVE TEST
