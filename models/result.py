"""Workflow result dataclasses."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True)
class AutomationResult:
    """Result returned by login/signup/batch workers."""

    email: str
    success_status: bool
    workflow: str
    error_reason: str = ""
    details: dict[str, Any] = field(default_factory=dict)
    completed_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def status_label(self) -> str:
        return "success" if self.success_status else "failed"
