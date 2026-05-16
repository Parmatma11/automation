"""Browser-assisted Google signup workflow."""

from __future__ import annotations

import csv
import logging
from pathlib import Path

from config.logging_config import SUCCESS_LEVEL
from config.settings import Settings
from core.exceptions import AutomationError, SignupFailure
from models.result import AutomationResult
from services.browser_oauth_service import BrowserOAuthService
from utils.helpers import ensure_parent
from utils.validators import validate_email


class GoogleSignupWorkflow:
    """Semi-automated BeBee signup for Gmail/Google OAuth accounts."""

    def __init__(self, settings: Settings, logger: logging.Logger) -> None:
        self.settings = settings
        self.logger = logger

    def run(
        self,
        *,
        email: str,
        first_name: str,
        last_name: str,
        password: str,
        location: str,
        timeout_seconds: int,
        output_path: Path | None = None,
        storage_state_path: Path | None = None,
        use_chrome_profile: bool = False,
        chrome_user_data_dir: Path | None = None,
        chrome_profile_directory: str = "Default",
    ) -> AutomationResult:
        try:
            email = validate_email(email, step="google_signup.validate_input")
            self.logger.info("Google signup started: %s", email, extra={"step": "google_signup.start"})
            self.logger.info(
                "A browser will open. Complete Google login manually, then wait for validation.",
                extra={"step": "google_signup.user_action_required"},
            )

            service = BrowserOAuthService(self.settings)
            session_payload = service.run_google_signup(
                expected_email=email,
                first_name=first_name,
                last_name=last_name,
                password=password,
                location=location,
                timeout_seconds=timeout_seconds,
                storage_state_path=storage_state_path,
                use_chrome_profile=use_chrome_profile,
                chrome_user_data_dir=chrome_user_data_dir,
                chrome_profile_directory=chrome_profile_directory,
            )

            result = AutomationResult(
                email=email,
                success_status=True,
                workflow="google-signup",
                details={"session": session_payload, "storage_state_path": str(storage_state_path or "")},
            )
            if output_path:
                self._write_result(output_path, result)
            self.logger.log(SUCCESS_LEVEL, "Google signup successful: %s", email, extra={"step": "google_signup.complete"})
            return result
        except AutomationError as exc:
            self.logger.error("%s", exc, extra={"step": exc.step}, exc_info=True)
            result = AutomationResult(email=email, success_status=False, workflow="google-signup", error_reason=str(exc))
            if output_path:
                self._write_result(output_path, result)
            return result
        except Exception as exc:
            wrapped = SignupFailure(
                "Unexpected Google signup workflow error",
                step="google_signup.unexpected",
                context={"email": email, "error": str(exc)},
            )
            self.logger.error("%s", wrapped, extra={"step": wrapped.step}, exc_info=True)
            result = AutomationResult(email=email, success_status=False, workflow="google-signup", error_reason=str(wrapped))
            if output_path:
                self._write_result(output_path, result)
            return result

    @staticmethod
    def _write_result(path: Path, result: AutomationResult) -> None:
        ensure_parent(path)
        exists = path.exists()
        with path.open("a", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=["email", "provider", "success_status", "error_reason"])
            if not exists:
                writer.writeheader()
            writer.writerow(
                {
                    "email": result.email,
                    "provider": "google",
                    "success_status": result.status_label,
                    "error_reason": result.error_reason,
                }
            )
