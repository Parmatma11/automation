"""Logging helpers."""

from __future__ import annotations

import logging
from typing import Any


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)


def log_exception(logger: logging.Logger, exc: Exception, *, step: str, **context: Any) -> None:
    """Log an exception with structured workflow context."""

    merged_context = getattr(exc, "context", {}) or {}
    merged_context.update(context)
    logger.error(
        "%s | context=%s",
        exc,
        merged_context,
        extra={"step": getattr(exc, "step", step)},
        exc_info=True,
    )
