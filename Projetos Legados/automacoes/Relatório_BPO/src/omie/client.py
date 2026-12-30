from __future__ import annotations

import copy
import json
import logging
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any

import requests

from src.config import (
    OMIE_APP_KEY,
    OMIE_APP_SECRET,
    OMIE_BASE_URL,
    OMIE_CACHE_TTL,
    OMIE_INTERVALO_ENTRE_REQUISICOES,
    OMIE_MAX_RETRIES,
    OMIE_TIMEOUT,
)


logger = logging.getLogger(__name__)


class OmieError(RuntimeError):
    """Erro base para problemas relacionados à API Omie."""


class OmieConfigurationError(OmieError):
    """Erro de configuração da integração Omie."""


class OmieBlockedError(OmieError):
    """A API Omie bloqueou temporariamente as requisições."""


class OmieRequestError(OmieError):
    """Erro ocorrido durante uma requisição à API Omie."""


class OmieClient:
    def __init__(self) -> None:
        if not OMIE_APP_KEY:
            raise OmieConfigurationError(
                "OMIE_APP_KEY não foi encontrada no arquivo .env."
            )

        if not OMIE_APP_SECRET:
            raise OmieConfigurationError(
                "OMIE_APP_SECRET não foi encontrada no arquivo .env."
            )

        self.app_key = OMIE_APP_KEY
        self.app_secret = OMIE_APP_SECRET

        self.base_url = OMIE_BASE_URL
        self.timeout = OMIE_TIMEOUT
        self.max_retries = OMIE_MAX_RETRIES
        self.request_interval = OMIE_INTERVALO_ENTRE_REQUISICOES
        self.cache_ttl = OMIE_CACHE_TTL

        self.session = requests.Session()

        self._last_request_at = 0.0

        self._cache: dict[str, tuple[float, Any]] = {}

    def request(
        self,
        endpoint: str,
        call: str,
        params: dict[str, Any],
        use_cache: bool = True,
    ) -> Any:
        """
        Executa uma chamada à API Omie.

        Trata:
        - autenticação;
        - intervalo mínimo entre requisições;
        - cache;
        - timeout;
        - erros HTTP;
        - HTTP 425;
        - HTTP 429;
        - erros 5xx;
        - retry com backoff.
        """

        url = self._build_url(endpoint)

        payload = {
            "call": call,
            "app_key": self.app_key,
            "app_secret": self.app_secret,
            "param": [params],
        }

        cache_key = self._build_cache_key(
            endpoint=endpoint,
            call=call,
            params=params,
        )

        if use_cache:
            cached_response = self._get_cache(cache_key)

            if cached_response is not None:
                logger.debug(
                    "Resposta obtida do cache: call=%s",
                    call,
                )

                return cached_response

        total_attempts = self.max_retries + 1

        for attempt in range(1, total_attempts + 1):

            self._respect_request_interval()

            logger.info(
                "Omie request: call=%s tentativa=%s/%s",
                call,
                attempt,
                total_attempts,
            )

            try:
                response = self.session.post(
                    url,
                    json=payload,
                    timeout=self.timeout,
                )

            except (requests.Timeout, requests.ConnectionError) as exc:

                if attempt == total_attempts:
                    raise OmieRequestError(
                        f"Falha de comunicação com a Omie após "
                        f"{total_attempts} tentativas."
                    ) from exc

                wait_seconds = self._backoff_seconds(attempt)

                logger.warning(
                    "Falha de comunicação com Omie. "
                    "Nova tentativa em %.1f segundos.",
                    wait_seconds,
                )

                time.sleep(wait_seconds)

                continue

            if response.status_code == 425:
                raise OmieBlockedError(
                    "A API Omie retornou HTTP 425. "
                    "As requisições foram interrompidas para evitar "
                    "prolongar o bloqueio."
                )

            if response.status_code == 429:

                if attempt == total_attempts:
                    raise OmieRequestError(
                        "A API Omie continuou retornando HTTP 429 "
                        "após o limite de tentativas."
                    )

                wait_seconds = self._get_retry_after(response)

                if wait_seconds is None:
                    wait_seconds = self._backoff_seconds(attempt)

                logger.warning(
                    "Rate limit da Omie atingido (HTTP 429). "
                    "Nova tentativa em %.1f segundos.",
                    wait_seconds,
                )

                time.sleep(wait_seconds)

                continue

            if 500 <= response.status_code <= 599:

                if attempt == total_attempts:
                    raise OmieRequestError(
                        f"A API Omie retornou HTTP "
                        f"{response.status_code} após "
                        f"{total_attempts} tentativas."
                    )

                wait_seconds = self._backoff_seconds(attempt)

                logger.warning(
                    "Erro HTTP %s da Omie. "
                    "Nova tentativa em %.1f segundos.",
                    response.status_code,
                    wait_seconds,
                )

                time.sleep(wait_seconds)

                continue

            if response.status_code >= 400:
                raise OmieRequestError(
                    self._build_http_error_message(response)
                )

            try:
                data = response.json()

            except requests.exceptions.JSONDecodeError as exc:
                raise OmieRequestError(
                    "A API Omie retornou uma resposta que não é JSON válido."
                ) from exc

            self._check_omie_error(data)

            if use_cache:
                self._set_cache(
                    cache_key=cache_key,
                    data=data,
                )

            return data

        raise OmieRequestError(
            "A requisição Omie terminou em um estado inesperado."
        )

    def _build_url(self, endpoint: str) -> str:
        endpoint = endpoint.strip("/")

        return f"{self.base_url.rstrip('/')}/{endpoint}/"

    def _respect_request_interval(self) -> None:
        now = time.monotonic()

        elapsed = now - self._last_request_at

        remaining = self.request_interval - elapsed

        if remaining > 0:
            time.sleep(remaining)

        self._last_request_at = time.monotonic()

    def _backoff_seconds(self, attempt: int) -> float:
        return float(2 ** (attempt - 1))

    def _get_retry_after(
        self,
        response: requests.Response,
    ) -> float | None:

        retry_after = response.headers.get("Retry-After")

        if not retry_after:
            return None

        try:
            return max(0.0, float(retry_after))

        except ValueError:
            pass

        try:
            retry_date = parsedate_to_datetime(retry_after)

            if retry_date.tzinfo is None:
                retry_date = retry_date.replace(
                    tzinfo=timezone.utc
                )

            now = datetime.now(timezone.utc)

            return max(
                0.0,
                (retry_date - now).total_seconds(),
            )

        except (TypeError, ValueError, OverflowError):
            return None

    def _build_cache_key(
        self,
        endpoint: str,
        call: str,
        params: dict[str, Any],
    ) -> str:

        cache_data = {
            "endpoint": endpoint,
            "call": call,
            "params": params,
        }

        return json.dumps(
            cache_data,
            sort_keys=True,
            ensure_ascii=False,
            default=str,
        )

    def _get_cache(
        self,
        cache_key: str,
    ) -> Any | None:

        cached = self._cache.get(cache_key)

        if cached is None:
            return None

        created_at, data = cached

        age = time.monotonic() - created_at

        if age > self.cache_ttl:
            del self._cache[cache_key]

            return None

        return copy.deepcopy(data)

    def _set_cache(
        self,
        cache_key: str,
        data: Any,
    ) -> None:

        self._cache[cache_key] = (
            time.monotonic(),
            copy.deepcopy(data),
        )

    def _check_omie_error(
        self,
        data: Any,
    ) -> None:

        if not isinstance(data, dict):
            return

        fault_string = data.get("faultstring")
        fault_code = data.get("faultcode")

        if fault_string or fault_code:

            message = fault_string or "Erro desconhecido retornado pela Omie."

            raise OmieRequestError(
                f"Erro retornado pela Omie: {message}"
            )

    def _build_http_error_message(
        self,
        response: requests.Response,
    ) -> str:

        try:
            body = response.json()

            if isinstance(body, dict):
                detail = (
                    body.get("faultstring")
                    or body.get("message")
                    or str(body)
                )
            else:
                detail = str(body)

        except requests.exceptions.JSONDecodeError:
            detail = response.text[:500]

        return (
            f"Erro HTTP {response.status_code} "
            f"ao consultar a API Omie. "
            f"Detalhe: {detail}"
        )