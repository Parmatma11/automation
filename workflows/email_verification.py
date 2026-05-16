"""Email verification workflow."""

from __future__ import annotations

import logging
from typing import Any

from config.logging_config import SUCCESS_LEVEL
from core.exceptions import AutomationError, VerificationFailure
from services.auth_service import AuthService
from services.email_service import EmailService


class EmailVerificationWorkflow:
    """Poll an inbox, extract a token/link, and submit it to BeBee."""

    def __init__(self, email_service: EmailService, auth_service: AuthService, logger: logging.Logger) -> None:
        self.email_service = email_service
        self.auth_service = auth_service
        self.logger = logger

    def run(self, recipient_email: str) -> dict[str, Any]:
        self.logger.info("Waiting for verification email: %s", recipient_email, extra={"step": "verification.poll"})
        try:
            token = self.email_service.wait_for_verification_token(recipient_email)
            if not token:
                raise VerificationFailure(
                    "Verification token extraction returned empty value",
                    step="verification.extract_token",
                    context={"recipient_email": recipient_email},
                )
            self.logger.info("Verification token/link extracted", extra={"step": "verification.extract_token"})
            result = self.auth_service.verify_email_token(token)
            self.logger.log(SUCCESS_LEVEL, "Email verification successful", extra={"step": "verification.complete"})
            return result
        except AutomationError:
            raise
        except Exception as exc:
            raise VerificationFailure(
                "Unexpected verification workflow error",
                step="verification.unexpected",
                context={"recipient_email": recipient_email, "error": str(exc)},
            ) from exc
