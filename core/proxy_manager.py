"""Proxy loading and allocation."""

from __future__ import annotations

import itertools
import threading
from pathlib import Path

from core.exceptions import ProxyFailure


class ProxyManager:
    """Thread-safe proxy provider.

    A proxy line may be either a full requests-compatible proxy URL
    (``http://user:pass@host:port``) or a bare ``host:port`` value, which is
    normalized to HTTP/HTTPS proxy entries.
    """

    def __init__(self, proxy_file: Path | None = None) -> None:
        self._lock = threading.Lock()
        self._proxies = self._load(proxy_file) if proxy_file else []
        self._cycle = itertools.cycle(self._proxies) if self._proxies else None

    @property
    def enabled(self) -> bool:
        return bool(self._proxies)

    def next_proxy(self) -> dict[str, str] | None:
        if not self._cycle:
            return None
        with self._lock:
            proxy = next(self._cycle)
        return {"http": proxy, "https": proxy}

    def _load(self, proxy_file: Path) -> list[str]:
        step = "proxy.load"
        if not proxy_file.exists():
            raise ProxyFailure("Proxy file not found", step=step, context={"path": str(proxy_file)})
        proxies: list[str] = []
        for line_number, raw_line in enumerate(proxy_file.read_text(encoding="utf-8").splitlines(), start=1):
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if "://" not in line:
                line = f"http://{line}"
            proxies.append(line)
        if not proxies:
            raise ProxyFailure("Proxy file contained no usable proxies", step=step, context={"path": str(proxy_file)})
        return proxies
