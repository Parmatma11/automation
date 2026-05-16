"""Runtime settings for the BeBee automation framework.

Values are intentionally environment-variable driven so credentials, mailbox
details, and local execution knobs do not have to be committed with code.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _bool_env(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _int_env(name: str, default: int) -> int:
    value = os.getenv(name)
    if not value:
        return default
    try:
        return int(value)
    except ValueError:
        return default


def _float_env(name: str, default: float) -> float:
    value = os.getenv(name)
    if not value:
        return default
    try:
        return float(value)
    except ValueError:
        return default


def _path_env(name: str, default: Path) -> Path:
    value = os.getenv(name)
    return Path(value).expanduser().resolve() if value else default


@dataclass(frozen=True)
class BeBeeUrls:
    """All BeBee URLs used by the workflows."""

    home: str = "https://bebee.com/"
    br_home: str = "https://bebee.com/br"
    login_page: str = "https://bebee.com/auth/login"
    session: str = "https://bebee.com/api/auth/session"
    csrf: str = "https://bebee.com/api/auth/csrf"
    credentials_callback: str = "https://bebee.com/api/auth/callback/credentials"
    users: str = "https://bebee.com/api/users"
    verify_email: str = "https://bebee.com/api/auth/verify-email"
    locations: str = "https://bebee.com/api/search/locations"
    upload_photo: str = "https://bebee.com/api/upload/photo"


@dataclass(frozen=True)
class EmailSettings:
    """IMAP settings for verification email polling."""

    imap_host: str = os.getenv("BEBEE_IMAP_HOST", "")
    imap_port: int = _int_env("BEBEE_IMAP_PORT", 993)
    imap_user: str = os.getenv("BEBEE_IMAP_USER", "")
    imap_password: str = os.getenv("BEBEE_IMAP_PASSWORD", "")
    mailbox: str = os.getenv("BEBEE_IMAP_MAILBOX", "INBOX")
    use_ssl: bool = _bool_env("BEBEE_IMAP_SSL", True)
    poll_interval_seconds: float = _float_env("BEBEE_EMAIL_POLL_INTERVAL", 5.0)
    timeout_seconds: float = _float_env("BEBEE_EMAIL_TIMEOUT", 180.0)
    sender_filter: str = os.getenv("BEBEE_EMAIL_SENDER_FILTER", "bebee")
    subject_filter: str = os.getenv("BEBEE_EMAIL_SUBJECT_FILTER", "verify")

    @property
    def configured(self) -> bool:
        return all([self.imap_host, self.imap_user, self.imap_password])


@dataclass(frozen=True)
class Settings:
    """Top-level application settings."""

    urls: BeBeeUrls = field(default_factory=BeBeeUrls)
    email: EmailSettings = field(default_factory=EmailSettings)
    request_timeout_seconds: float = _float_env("BEBEE_REQUEST_TIMEOUT", 30.0)
    retry_total: int = _int_env("BEBEE_RETRY_TOTAL", 3)
    retry_backoff_factor: float = _float_env("BEBEE_RETRY_BACKOFF", 0.5)
    max_workers: int = _int_env("BEBEE_MAX_WORKERS", 3)
    user_agent: str = os.getenv(
        "BEBEE_USER_AGENT",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0 Safari/537.36",
    )
    log_level: str = os.getenv("BEBEE_LOG_LEVEL", "INFO")
    log_file: Path = _path_env("BEBEE_LOG_FILE", PROJECT_ROOT / "logs" / "automation.log")
    successful_accounts_csv: Path = _path_env(
        "BEBEE_SUCCESSFUL_ACCOUNTS_CSV",
        PROJECT_ROOT / "output" / "successful_accounts.csv",
    )
    default_photo_path: Path | None = (
        _path_env("BEBEE_DEFAULT_PHOTO", Path(os.getenv("BEBEE_DEFAULT_PHOTO", "")))
        if os.getenv("BEBEE_DEFAULT_PHOTO")
        else None
    )
    verify_ssl: bool = _bool_env("BEBEE_VERIFY_SSL", True)

    def ensure_directories(self, paths: Iterable[Path] | None = None) -> None:
        """Create framework output directories if they are missing."""

        targets = list(paths or [])
        targets.extend(
            [
                PROJECT_ROOT / "input",
                PROJECT_ROOT / "output",
                PROJECT_ROOT / "logs",
                self.log_file.parent,
                self.successful_accounts_csv.parent,
            ]
        )
        for path in targets:
            path.mkdir(parents=True, exist_ok=True)


settings = Settings()
