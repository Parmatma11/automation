"""Small reusable helpers."""

from __future__ import annotations

import secrets
import string
from pathlib import Path


def ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def redact(value: str, keep: int = 2) -> str:
    """Return a safe-to-log representation of a secret-like string."""

    if not value:
        return ""
    if len(value) <= keep:
        return "*" * len(value)
    return f"{value[:keep]}{'*' * max(4, len(value) - keep)}"


def generate_password(length: int = 18) -> str:
    """Generate a strong default password for manual signup runs."""

    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    return "".join(secrets.choice(alphabet) for _ in range(length))
