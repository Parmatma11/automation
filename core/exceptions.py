"""Typed exceptions used throughout the automation framework."""

from __future__ import annotations

from typing import Any


class AutomationError(Exception):
    """Base exception that carries workflow step and context."""

    def __init__(self, message: str, *, step: str, context: dict[str, Any] | None = None) -> None:
        self.step = step
        self.context = context or {}
        super().__init__(message)

    def __str__(self) -> str:
        if not self.context:
            return f"{self.args[0]} (step={self.step})"
        return f"{self.args[0]} (step={self.step}, context={self.context})"


class ProxyFailure(AutomationError):
    """Raised when proxy loading or proxy-backed requests fail."""


class RequestFailure(AutomationError):
    """Raised when HTTP transport fails."""


class LoginFailure(AutomationError):
    """Raised when login cannot be completed or validated."""


class SignupFailure(AutomationError):
    """Raised when signup cannot be completed or validated."""


class VerificationFailure(AutomationError):
    """Raised when email verification cannot be completed."""


class ParsingFailure(AutomationError):
    """Raised when expected tokens or links cannot be parsed."""
