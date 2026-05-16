"""Account-related dataclasses."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class LoginCredentials:
    """Credentials required for login."""

    email: str
    password: str


@dataclass(frozen=True)
class SignupProfile:
    """Data required to create a BeBee account."""

    email: str
    password: str
    first_name: str
    last_name: str
    headline: str = ""
    location_query: str = "Brazil"
    locale: str = "en"
    photo_path: Path | None = None

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()


@dataclass(frozen=True)
class AccountSession:
    """Validated authenticated account state."""

    email: str
    user_id: str | None = None
    name: str | None = None
    raw: dict | None = None
