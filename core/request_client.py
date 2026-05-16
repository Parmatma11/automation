"""HTTP client wrapper around requests.Session."""

from __future__ import annotations

import json
from typing import Any

import requests
from requests import Response, Session

from config.settings import Settings
from core.exceptions import ParsingFailure, ProxyFailure, RequestFailure


class RequestClient:
    """Small transport layer that centralizes timeouts and errors."""

    def __init__(self, session: Session, settings: Settings) -> None:
        self.session = session
        self.settings = settings

    def request(
        self,
        method: str,
        url: str,
        *,
        step: str,
        expected_statuses: tuple[int, ...] = (200,),
        allow_redirects: bool = True,
        **kwargs: Any,
    ) -> Response:
        """Send an HTTP request and raise a typed error for transport/status failures."""

        kwargs.setdefault("timeout", self.settings.request_timeout_seconds)
        kwargs.setdefault("verify", self.settings.verify_ssl)
        try:
            response = self.session.request(method, url, allow_redirects=allow_redirects, **kwargs)
        except requests.exceptions.ProxyError as exc:
            raise ProxyFailure("Proxy-backed request failed", step=step, context={"url": url}) from exc
        except requests.RequestException as exc:
            raise RequestFailure("HTTP request failed", step=step, context={"url": url, "method": method}) from exc

        if expected_statuses and response.status_code not in expected_statuses:
            raise RequestFailure(
                "Unexpected HTTP status",
                step=step,
                context={
                    "url": url,
                    "method": method,
                    "status_code": response.status_code,
                    "response_preview": response.text[:500],
                },
            )
        return response

    def get(self, url: str, *, step: str, **kwargs: Any) -> Response:
        return self.request("GET", url, step=step, **kwargs)

    def post(self, url: str, *, step: str, **kwargs: Any) -> Response:
        return self.request("POST", url, step=step, **kwargs)

    def json(self, response: Response, *, step: str) -> dict[str, Any]:
        """Parse response JSON with contextual errors."""

        try:
            payload = response.json()
        except json.JSONDecodeError as exc:
            raise ParsingFailure(
                "Expected JSON response",
                step=step,
                context={"status_code": response.status_code, "response_preview": response.text[:500]},
            ) from exc
        if not isinstance(payload, dict):
            raise ParsingFailure("Expected JSON object", step=step, context={"type": type(payload).__name__})
        return payload
