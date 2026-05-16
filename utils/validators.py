"""Input validation utilities."""

from __future__ import annotations

import re
from pathlib import Path

from core.exceptions import ParsingFailure


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def validate_email(email: str, *, step: str = "validate_email") -> str:
    normalized = email.strip().lower()
    if not EMAIL_RE.match(normalized):
        raise ParsingFailure("Invalid email address", step=step, context={"email": email})
    return normalized


def validate_password(password: str, *, step: str = "validate_password") -> str:
    if not password or len(password) < 6:
        raise ParsingFailure(
            "Password must contain at least 6 characters",
            step=step,
            context={"password_length": len(password or "")},
        )
    return password


def validate_existing_file(path: Path, *, step: str) -> Path:
    if not path.exists() or not path.is_file():
        raise ParsingFailure("File does not exist", step=step, context={"path": str(path)})
    return path
