"""Signup workflow orchestration."""

from __future__ import annotations

import logging

from config.logging_config import SUCCESS_LEVEL
from config.settings import Settings
from core.csv_manager import CsvManager
from core.exceptions import AutomationError, SignupFailure
from core.request_client import RequestClient
from core.session_manager import SessionManager
from models.account import LoginCredentials, SignupProfile
from models.result import AutomationResult
from services.auth_service import AuthService
from services.email_service import EmailService
from services.location_service import LocationService
from services.upload_service import UploadService
from utils.validators import validate_email, validate_password
from workflows.email_verification import EmailVerificationWorkflow


class SignupWorkflow:
    """End-to-end BeBee signup workflow."""

    def __init__(self, settings: Settings, session_manager: SessionManager, logger: logging.Logger) -> None:
        self.settings = settings
        self.session_manager = session_manager
        self.logger = logger

    def run(self, profile: SignupProfile, proxies: dict[str, str] | None = None) -> AutomationResult:
        try:
            profile = SignupProfile(
                email=validate_email(profile.email, step="signup.validate_input"),
                password=validate_password(profile.password, step="signup.validate_input"),
                first_name=profile.first_name.strip(),
                last_name=profile.last_name.strip(),
                headline=profile.headline.strip(),
                location_query=profile.location_query.strip() or "Brazil",
                locale=profile.locale,
                photo_path=profile.photo_path or self.settings.default_photo_path,
            )
            self.logger.info("Signup started: %s", profile.email, extra={"step": "signup.start"})

            session = self.session_manager.create_session(proxies=proxies)
            client = RequestClient(session, self.settings)
            auth_service = AuthService(client, self.settings)
            location_service = LocationService(client, self.settings)
            upload_service = UploadService(client, self.settings)
            email_service = EmailService(self.settings.email)
            verification_workflow = EmailVerificationWorkflow(email_service, auth_service, self.logger)

            auth_service.perform_startup_requests()
            location = location_service.search_first(profile.location_query)
            signup_response = auth_service.create_user(profile, location)
            verification_response = verification_workflow.run(profile.email)

            credentials = LoginCredentials(profile.email, profile.password)
            csrf_token = auth_service.fetch_csrf_token()
            auth_service.submit_credentials(credentials, csrf_token)
            account_session = auth_service.validate_authenticated_session(credentials, step="signup.validate_session")

            upload_response = {}
            if profile.photo_path:
                upload_response = upload_service.upload_profile_photo(profile.photo_path)

            CsvManager.write_successful_account(self.settings.successful_accounts_csv, credentials)
            self.logger.log(SUCCESS_LEVEL, "Signup successful: %s", profile.email, extra={"step": "signup.complete"})
            return AutomationResult(
                email=profile.email,
                success_status=True,
                workflow="signup",
                details={
                    "signup_response": signup_response,
                    "verification_response": verification_response,
                    "upload_response": upload_response,
                    "user_id": account_session.user_id,
                },
            )
        except AutomationError as exc:
            self.logger.error("%s", exc, extra={"step": exc.step}, exc_info=True)
            return AutomationResult(
                email=profile.email,
                success_status=False,
                workflow="signup",
                error_reason=str(exc),
            )
        except Exception as exc:
            wrapped = SignupFailure(
                "Unexpected signup workflow error",
                step="signup.unexpected",
                context={"email": profile.email, "error": str(exc)},
            )
            self.logger.error("%s", wrapped, extra={"step": wrapped.step}, exc_info=True)
            return AutomationResult(
                email=profile.email,
                success_status=False,
                workflow="signup",
                error_reason=str(wrapped),
            )
