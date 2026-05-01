"""Resilient HTTP client for the Expense Tracker backend.

Wraps httpx with tight timeouts and bounded exponential-backoff retries on
transient network errors. Application errors (4xx) are surfaced as APIError
without retry; only connection-level failures are retried.
"""
from __future__ import annotations

import logging
from typing import Any, Optional

import httpx
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

logger = logging.getLogger(__name__)

# Connect timeouts kept short so the UI fails fast when the backend is asleep.
DEFAULT_TIMEOUT = httpx.Timeout(connect=5.0, read=15.0, write=10.0, pool=5.0)


class APIError(Exception):
    """Raised when the backend returns a non-2xx response we cannot recover from."""

    def __init__(
        self,
        message: str,
        status_code: Optional[int] = None,
        payload: Any = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.payload = payload


_RETRIABLE = (
    httpx.ConnectError,
    httpx.ReadTimeout,
    httpx.RemoteProtocolError,
    httpx.ConnectTimeout,
)


class ExpenseAPIClient:
    """Thin client for the Expense Tracker REST API."""

    def __init__(self, base_url: str, timeout: httpx.Timeout = DEFAULT_TIMEOUT) -> None:
        if not base_url:
            raise ValueError("base_url is required")
        self.base_url = base_url.rstrip("/")
        self._client = httpx.Client(base_url=self.base_url, timeout=timeout)

    def close(self) -> None:
        self._client.close()

    # -- public API -----------------------------------------------------

    def health(self) -> bool:
        try:
            r = self._request("GET", "/health")
            return r.status_code == 200
        except Exception:
            return False

    def create_expense(self, payload: dict, idempotency_key: str) -> dict:
        headers = {"Idempotency-Key": idempotency_key}
        r = self._request("POST", "/api/v1/expenses", json=payload, headers=headers)
        if r.status_code in (200, 201):
            return r.json()
        self._raise_for_status(r)

    def list_expenses(
        self, category: Optional[str] = None, sort: str = "date_desc"
    ) -> dict:
        params: dict[str, str] = {"sort": sort}
        if category:
            params["category"] = category
        r = self._request("GET", "/api/v1/expenses", params=params)
        if r.status_code == 200:
            return r.json()
        self._raise_for_status(r)

    # -- internals ------------------------------------------------------

    @retry(
        reraise=True,
        retry=retry_if_exception_type(_RETRIABLE),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=0.5, min=0.5, max=4),
        before_sleep=before_sleep_log(logger, logging.WARNING),
    )
    def _request(self, method: str, path: str, **kwargs) -> httpx.Response:
        return self._client.request(method, path, **kwargs)

    @staticmethod
    def _raise_for_status(r: httpx.Response) -> None:
        try:
            payload = r.json()
            message = (
                payload.get("error", {}).get("message")
                or payload.get("detail")
                or f"Request failed with status {r.status_code}"
            )
        except Exception:
            payload = r.text
            message = f"Request failed with status {r.status_code}"
        raise APIError(message, status_code=r.status_code, payload=payload)
