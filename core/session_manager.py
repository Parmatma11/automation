"""Centralized requests.Session creation."""

from __future__ import annotations

from requests import Session
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from config.settings import Settings


class SessionManager:
    """Factory for configured HTTP sessions."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def create_session(self, proxies: dict[str, str] | None = None, user_agent: str | None = None) -> Session:
        """Create a requests session with shared headers, retries, cookies, and optional proxies."""

        session = Session()
        session.headers.update(
            {
                "User-Agent": user_agent or self.settings.user_agent,
                "Accept": "application/json, text/plain, */*",
                "Accept-Language": "en-US,en;q=0.9",
                "Origin": "https://bebee.com",
                "Referer": "https://bebee.com/",
                "Connection": "keep-alive",
            }
        )
        if proxies:
            session.proxies.update(proxies)

        retry = Retry(
            total=self.settings.retry_total,
            connect=self.settings.retry_total,
            read=self.settings.retry_total,
            status=self.settings.retry_total,
            backoff_factor=self.settings.retry_backoff_factor,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"),
            raise_on_status=False,
        )
        adapter = HTTPAdapter(max_retries=retry, pool_connections=50, pool_maxsize=50)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        return session
