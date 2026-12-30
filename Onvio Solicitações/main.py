import time
from pathlib import Path
import requests
from Browser_Manager.chrome_ import Chrome_Manager
from Browser_Manager.Tools.Onvio.login import Onvio
import config as c
from Services.services import to_correct

# Erros de rede que valem a pena tentar de novo
RETRIABLE_EXCEPTIONS = (
    requests.ConnectionError,
    requests.Timeout,
)

# Quantas tentativas por requisição
MAX_RETRIES = 3
RETRY_DELAY = 2  # segundos


class Process:
    def __init__(
        self,
        email=None,
        password=None,
        department=None,
        subject=None,
        description=None,
        files=None,
        clients=None,
        clients_path=None,
    ):
        # Validação defensiva: falha cedo, com mensagem clara
        if any(
            var is None
            for var in (email, password, department, subject, description)
        ):
            raise ValueError(
                "Os campos Email, Senha, Departamento, Assunto e Descrição precisam ser preenchidos!"
            )

        if not clients:
            raise ValueError(
                "O processo só será executado após selecionar pelo menos 1 cliente."
            )

        self.email = email
        self.password = password
        self.description = description
        self.payload = {
            "serviceRequestType": "GENERIC",
            "clientExpanded": {"id": None},
            "departmentId": department,
            "description": self.description,
            "requestWay": "OTHER",
            "subject": subject,
        }
        self.base_url = "https://onvio.com.br/api/service-requesting/v1"

        self.files = self.normalize(files)
        self.clients = clients
        self.clients_path = Path(clients_path) if clients_path else None

        self.headers = {
            "Authorization": self.authenticate(),
            "Content-Type": "application/json",
        }

    # --------------------------------------------------------
    # Authentication
    # --------------------------------------------------------
    def authenticate(self):
        browser = None
        try:
            browser = Chrome_Manager(
                arg_options=c.chrome["args"],
                prefs=None,
                url=c.chrome["url"],
                destination=c.chrome["destination"],
            )
            onvio = Onvio(self.email, self.password, browser)
            token = onvio.login()
        finally:
            # Fecha o browser sem mascarar a exceção original
            if browser is not None:
                try:
                    browser.close()
                except Exception:
                    pass

        if not token or "UDSLongToken" not in token:
            raise RuntimeError(
                "Token do Onvio inválido ou ausente. Verifique credenciais e "
                "conectividade com a plataforma."
            )

        # Garante que o valor após o prefixo não está vazio
        token_value = token.replace("UDSLongToken", "", 1).strip()
        if not token_value:
            raise RuntimeError(
                "Token do Onvio veio vazio após o prefixo 'UDSLongToken'."
            )

        return token

    # --------------------------------------------------------
    # Normalization
    # --------------------------------------------------------
    def normalize(self, entry):
        if entry is None:
            return []
        if isinstance(entry, (str, Path)):
            entry = [entry]
        paths = [Path(p) for p in entry]
        for p in paths:
            if not p.is_file():
                raise FileNotFoundError(f"Anexo não encontrado: {p}")
        return paths

    # --------------------------------------------------------
    # HTTP helper with retry
    # --------------------------------------------------------
    def _post(self, url, *, headers, **kwargs):
        # POST não idempotente: não repetir automaticamente após timeout.
        return requests.post(url, headers=headers, timeout=60, **kwargs)

    # --------------------------------------------------------
    # Onvio API
    # --------------------------------------------------------
    def create_ticket(self, client, client_id):
        payload = {**self.payload, "clientExpanded": {"id": client_id}}
        response = self._post(
            f"{self.base_url}/tickets/generic",
            headers=self.headers,
            json=payload,
        )
        if response.status_code not in (200, 201):
            raise RuntimeError(
                f"Não foi possível criar o ticket para {client['company_name']} "
                f"(HTTP {response.status_code}): {response.text}"
            )
        location = response.headers.get("location") or response.headers.get("Location")
        if not location:
            raise RuntimeError(
                f"Header 'Location' ausente ao criar ticket para {client['company_name']}"
            )
        return location.rstrip("/").split("/")[-1]

    def create_topic(self, ticket_id):
        payload = {
            "description": self.description,
            "status": 4,
        }
        response = self._post(
            f"{self.base_url}/tickets/{ticket_id}/topics",
            headers=self.headers,
            json=payload,
        )
        if response.status_code not in (200, 201):
            raise RuntimeError(
                f"Falha ao criar tópico (HTTP {response.status_code}): {response.text}"
            )

    def upload_files(self, ticket_id, paths):
        mime_types = {
            ".pdf": "application/pdf",
            ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            ".xls": "application/vnd.ms-excel",
            ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ".doc": "application/msword",
            ".csv": "text/csv",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        }
        upload_headers = {
            k: v for k, v in self.headers.items() if k != "Content-Type"
        }

        failed = []
        for path in paths:
            mime = mime_types.get(path.suffix.lower(), "application/octet-stream")
            try:
                with open(path, "rb") as file_handle:
                    response = self._post(
                        f"{self.base_url}/tickets/{ticket_id}/attachments",
                        headers=upload_headers,
                        files={"file[]": (path.name, file_handle, mime)},
                    )
                if response.status_code != 201:
                    failed.append(
                        f"{path.name} (HTTP {response.status_code}: {response.text})"
                    )
            except FileNotFoundError:
                failed.append(f"{path.name} (arquivo não encontrado)")
            except Exception as e:
                failed.append(f"{path.name} ({e})")

        if failed:
            raise RuntimeError(
                "Falha no upload de: " + "; ".join(failed)
            )

    # --------------------------------------------------------
    # Orchestration
    # --------------------------------------------------------
    def execute(self, progress=None):
        results = []
        for client in self.clients:
            started = time.perf_counter()
            ticket_id = None
            stage = 'ticket'
            company_name = client["company_name"]
            client_id = client.get("onvio_id")
            codigo_dominio = client.get("codigo_dominio")

            # Recupera automaticamente o Client ID quando estiver ausente.
            if not client_id and codigo_dominio and self.clients_path:
                try:
                    client_id = to_correct(
                        self.headers["Authorization"],
                        codigo_dominio,
                        self.clients_path,
                    )
                    if client_id:
                        client["onvio_id"] = client_id
                        print(
                            f"[CLIENT ID RECUPERADO] {company_name} "
                            f"- Código Domínio {codigo_dominio}"
                        )
                except (requests.RequestException, ValueError, OSError) as e:
                    print(
                        f"[AVISO] Não foi possível recuperar o Client ID "
                        f"de {company_name}: {e}"
                    )

            if not client_id:
                results.append(
                    (
                        company_name,
                        "ERRO",
                        "Client ID ausente e não foi possível localizar "
                        "o cliente pelo Código Domínio.",
                        None, "cliente", time.perf_counter()-started,
                    )
                )
                print(f"[ERRO] {company_name} - Client ID não localizado")
                if progress:
                    progress(len(results), results[-1])
                continue

            # Decide arquivos (por cliente ou fixos).
            if "files" in client:
                client_files = client["files"]
                if not client_files:
                    results.append(
                        (company_name, "SEM_ANEXO", "Nenhum arquivo encontrado para este cliente", None, "anexo", time.perf_counter()-started)
                    )
                    print(f"[SEM ANEXO] {company_name} - sem arquivo, pulado")
                    if progress:
                        progress(len(results), results[-1])
                    continue
            else:
                client_files = self.files

            try:
                try:
                    ticket_id = self.create_ticket(client, client_id)
                except RuntimeError as e:
                    mensagem = str(e).lower()
                    erro_cliente = (
                        any(status in mensagem for status in ("http 400", "http 404", "http 422"))
                        and any(
                            termo in mensagem
                            for termo in (
                                "client", "cliente", "company", "companyexpanded",
                                "clientexpanded", "not found", "não encontrado",
                                "nao encontrado", "não localizado", "nao localizado",
                            )
                        )
                    )
                    if not erro_cliente or not codigo_dominio or not self.clients_path:
                        raise

                    novo_client_id = to_correct(
                        self.headers["Authorization"],
                        codigo_dominio,
                        self.clients_path,
                    )
                    if not novo_client_id or novo_client_id == client_id:
                        raise

                    client_id = novo_client_id
                    client["onvio_id"] = novo_client_id
                    ticket_id = self.create_ticket(client, client_id)

                stage = 'topico'
                self.create_topic(ticket_id)
                stage = 'anexo'
                self.upload_files(ticket_id, client_files)
                results.append((company_name, "OK", "", ticket_id, "concluido", time.perf_counter()-started))
                print(f"[OK] {company_name} - ticket {ticket_id}")

            except (requests.RequestException, RuntimeError, FileNotFoundError, OSError) as e:
                # Falhas esperadas: erro de rede, arquivo, API do Onvio
                results.append((company_name, "PARCIAL" if ticket_id else "RESULTADO_INCERTO" if isinstance(e, requests.RequestException) else "ERRO", str(e), ticket_id, stage, time.perf_counter()-started))
                print(f"[ERRO] {company_name} - {e}")

            except Exception as e:
                # Erros inesperados: registra tipo para diagnóstico,
                # mas NÃO propaga (mantém o loop)
                results.append(
                    (company_name, "ERRO_INTERNO", f"{type(e).__name__}: {e}", ticket_id, stage, time.perf_counter()-started)
                )
                print(f"[ERRO INTERNO] {company_name} - {type(e).__name__}: {e}")
            finally:
                if progress:
                    progress(len(results), results[-1])
        return results