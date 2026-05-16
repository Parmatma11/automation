"""CSV readers and thread-safe writers."""

from __future__ import annotations

import csv
import threading
from pathlib import Path
from typing import Iterable

from core.exceptions import ParsingFailure
from models.account import LoginCredentials
from models.result import AutomationResult
from utils.helpers import ensure_parent
from utils.validators import validate_email, validate_password


class CsvManager:
    """CSV helpers for account input and result output."""

    @staticmethod
    def read_login_credentials(path: Path) -> list[LoginCredentials]:
        step = "csv.read_login_credentials"
        if not path.exists():
            raise ParsingFailure("Input CSV not found", step=step, context={"path": str(path)})

        accounts: list[LoginCredentials] = []
        with path.open("r", newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            missing = {"email", "password"} - set(reader.fieldnames or [])
            if missing:
                raise ParsingFailure("Input CSV missing required columns", step=step, context={"missing": sorted(missing)})
            for row_number, row in enumerate(reader, start=2):
                try:
                    accounts.append(
                        LoginCredentials(
                            email=validate_email(row.get("email", ""), step=step),
                            password=validate_password(row.get("password", ""), step=step),
                        )
                    )
                except ParsingFailure as exc:
                    exc.context.update({"row_number": row_number})
                    raise
        return accounts

    @staticmethod
    def write_successful_account(path: Path, credentials: LoginCredentials) -> None:
        ensure_parent(path)
        exists = path.exists()
        with path.open("a", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=["email", "password"])
            if not exists:
                writer.writeheader()
            writer.writerow({"email": credentials.email, "password": credentials.password})


class ThreadSafeResultWriter:
    """Append batch results to a CSV with a threading lock."""

    fieldnames = ["email", "password", "success_status", "error_reason"]

    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()
        ensure_parent(path)
        with self.path.open("w", newline="", encoding="utf-8") as handle:
            csv.DictWriter(handle, fieldnames=self.fieldnames).writeheader()

    def write(self, credentials: LoginCredentials, result: AutomationResult) -> None:
        with self._lock:
            with self.path.open("a", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=self.fieldnames)
                writer.writerow(
                    {
                        "email": credentials.email,
                        "password": credentials.password,
                        "success_status": result.status_label,
                        "error_reason": result.error_reason,
                    }
                )

    def write_many(self, rows: Iterable[tuple[LoginCredentials, AutomationResult]]) -> None:
        for credentials, result in rows:
            self.write(credentials, result)
