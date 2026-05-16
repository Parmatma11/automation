"""Login workflow orchestration."""

from __future__ import annotations

import logging

from config.logging_config import SUCCESS_LEVEL
from config.settings import Settings
from core.exceptions import AutomationError, LoginFailure
from core.request_client import RequestClient
from core.session_manager import SessionManager
from models.account import LoginCredentials
from models.result import AutomationResult
from services.auth_service import AuthService
from utils.validators import validate_email, validate_password


class LoginWorkflow:
    """End-to-end login workflow."""

    def __init__(self, settings: Settings, session_manager: SessionManager, logger: logging.Logger) -> None:
        self.settings = settings
        self.session_manager = session_manager
        self.logger = logger

    def run(self, credentials: LoginCredentials, proxies: dict[str, str] | None = None) -> AutomationResult:
        try:
            email = validate_email(credentials.email, step="login.validate_input")
            password = validate_password(credentials.password, step="login.validate_input")
            credentials = LoginCredentials(email=email, password=password)

            self.logger.info("Login started: %s", credentials.email, extra={"step": "login.start"})
            session = self.session_manager.create_session(proxies=proxies)
            client = RequestClient(session, self.settings)
            auth_service = AuthService(client, self.settings)

            auth_service.load_login_page()
            auth_service.fetch_session(step="login.initial_session", require_user=False)
            csrf_token = auth_service.fetch_csrf_token()
            auth_service.submit_credentials(credentials, csrf_token)
            account_session = auth_service.validate_authenticated_session(credentials)
            self.logger.log(
                SUCCESS_LEVEL,
                "Login successful: %s",
                account_session.email,
                extra={"step": "login.complete"},
            )
            return AutomationResult(
                email=credentials.email,
                success_status=True,
                workflow="login",
                details={"user_id": account_session.user_id, "name": account_session.name},
            )
        except AutomationError as exc:
            self.logger.error("%s", exc, extra={"step": exc.step}, exc_info=True)
            return AutomationResult(
                email=credentials.email,
                success_status=False,
                workflow="login",
                error_reason=str(exc),
            )
        except Exception as exc:
            wrapped = LoginFailure(
                "Unexpected login workflow error",
                step="login.unexpected",
                context={"email": credentials.email, "error": str(exc)},
            )
            self.logger.error("%s", wrapped, extra={"step": wrapped.step}, exc_info=True)
            return AutomationResult(
                email=credentials.email,
                success_status=False,
                workflow="login",
                error_reason=str(wrapped),
            )
