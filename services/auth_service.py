"""BeBee authentication and account API service."""

from __future__ import annotations

from typing import Any

from config.settings import Settings
from core.exceptions import LoginFailure, ParsingFailure, SignupFailure, VerificationFailure
from core.request_client import RequestClient
from models.account import AccountSession, LoginCredentials, SignupProfile


AUTH_COOKIE_HINTS = (
    "next-auth.session-token",
    "__Secure-next-auth.session-token",
    "bebee",
    "session",
)


class AuthService:
    """HTTP operations for signup, login, session validation, and verification."""

    def __init__(self, client: RequestClient, settings: Settings) -> None:
        self.client = client
        self.settings = settings

    def perform_startup_requests(self) -> None:
        """Prime cookies and app state before signup."""

        self.client.get(self.settings.urls.home, step="signup.startup.home", expected_statuses=(200, 301, 302))
        self.client.get(self.settings.urls.br_home, step="signup.startup.br", expected_statuses=(200, 301, 302))
        self.fetch_session(step="signup.startup.session", require_user=False)

    def load_login_page(self) -> None:
        self.client.get(self.settings.urls.login_page, step="login.load_page", expected_statuses=(200, 301, 302))

    def fetch_session(self, *, step: str, require_user: bool = False) -> dict[str, Any]:
        response = self.client.get(self.settings.urls.session, step=step, expected_statuses=(200,))
        payload = self.client.json(response, step=step)
        if require_user and not self._extract_user(payload):
            raise LoginFailure("Authenticated user missing from session response", step=step, context={"payload": payload})
        return payload

    def fetch_csrf_token(self) -> str:
        step = "login.fetch_csrf"
        response = self.client.get(self.settings.urls.csrf, step=step, expected_statuses=(200,))
        payload = self.client.json(response, step=step)
        token = payload.get("csrfToken") or payload.get("csrf") or payload.get("token")
        if not isinstance(token, str) or not token.strip():
            raise ParsingFailure("CSRF token missing", step=step, context={"payload": payload})
        return token

    def submit_credentials(self, credentials: LoginCredentials, csrf_token: str) -> dict[str, Any]:
        """Submit credentials to the NextAuth callback endpoint."""

        step = "login.submit_credentials"
        form_data = {
            "email": credentials.email,
            "password": credentials.password,
            "csrfToken": csrf_token,
            "callbackUrl": self.settings.urls.home,
            "json": "true",
        }
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "Referer": self.settings.urls.login_page,
        }
        response = self.client.post(
            self.settings.urls.credentials_callback,
            step=step,
            data=form_data,
            headers=headers,
            expected_statuses=(200, 302, 400, 401, 403),
            allow_redirects=False,
        )
        payload = self._safe_json(response, step=step)
        if response.status_code in {400, 401, 403}:
            raise LoginFailure(
                "Credential callback rejected login",
                step=step,
                context={"status_code": response.status_code, "payload": payload},
            )
        if payload and payload.get("error"):
            raise LoginFailure("Credential callback returned an error", step=step, context={"payload": payload})
        return payload

    def validate_authenticated_session(self, credentials: LoginCredentials, *, step: str = "login.validate") -> AccountSession:
        """Confirm login using session JSON, cookies, and user identity."""

        payload = self.fetch_session(step=step, require_user=True)
        user = self._extract_user(payload)
        if not user:
            raise LoginFailure("No user object in session response", step=step, context={"payload": payload})

        returned_email = str(user.get("email") or "").strip().lower()
        if returned_email and returned_email != credentials.email.lower():
            raise LoginFailure(
                "Authenticated session belongs to a different email",
                step=step,
                context={"expected_email": credentials.email, "returned_email": returned_email},
            )

        if not self.has_auth_cookie():
            raise LoginFailure("Authenticated session cookie missing", step=step, context={"cookies": self.cookie_names()})

        return AccountSession(
            email=returned_email or credentials.email,
            user_id=str(user.get("id")) if user.get("id") is not None else None,
            name=str(user.get("name")) if user.get("name") is not None else None,
            raw=payload,
        )

    def create_user(self, profile: SignupProfile, location: dict[str, Any] | None) -> dict[str, Any]:
        """Create a BeBee user account.

        The payload uses common field names and keeps location as the raw object
        returned by the location endpoint so endpoint drift is easier to debug.
        """

        step = "signup.create_user"
        location_name = self._location_name(location) or profile.location_query
        country_code = self._country_code(location, fallback=profile.locale.upper())
        payload = {
            "firstname": profile.first_name,
            "lastname": profile.last_name,
            "email": profile.email,
            "password": profile.password,
            "interface_lang": profile.locale,
            "country": country_code,
            "location_name": location_name,
            "profile_type": "job_seeker",
        }
        location_geo_point = self._location_geo_point(location)
        if location_geo_point:
            payload["location_geo_point"] = location_geo_point
        if profile.headline:
            payload["headline"] = profile.headline
        response = self.client.post(
            self.settings.urls.users,
            step=step,
            json=payload,
            expected_statuses=(200, 201, 202, 400, 409, 422),
        )
        response_payload = self._safe_json(response, step=step)
        if response.status_code in {400, 409, 422} or self._has_error(response_payload):
            raise SignupFailure(
                "User creation failed",
                step=step,
                context={"status_code": response.status_code, "payload": response_payload},
            )
        if not self._signup_response_has_identity(response_payload, profile.email):
            raise SignupFailure(
                "Signup response did not include expected account identity",
                step=step,
                context={"payload": response_payload},
            )
        return response_payload

    def verify_email_token(self, token_or_url: str) -> dict[str, Any]:
        step = "verification.submit_token"
        token = token_or_url.strip()
        payload = {"token": token}
        if token.startswith("http://") or token.startswith("https://"):
            payload = {"url": token}
        response = self.client.post(
            self.settings.urls.verify_email,
            step=step,
            json=payload,
            expected_statuses=(200, 201, 202, 400, 401, 403, 404, 410, 422),
        )
        response_payload = self._safe_json(response, step=step)
        if response.status_code >= 400 or self._has_error(response_payload):
            raise VerificationFailure(
                "Verification endpoint rejected token",
                step=step,
                context={"status_code": response.status_code, "payload": response_payload},
            )
        if not self._verification_response_successful(response_payload):
            raise VerificationFailure(
                "Verification response did not confirm success",
                step=step,
                context={"payload": response_payload},
            )
        return response_payload

    def has_auth_cookie(self) -> bool:
        cookie_names = self.cookie_names()
        return any(any(hint in name for hint in AUTH_COOKIE_HINTS) for name in cookie_names)

    def cookie_names(self) -> list[str]:
        return [cookie.name for cookie in self.client.session.cookies]

    def _safe_json(self, response, *, step: str) -> dict[str, Any]:
        if not response.text.strip():
            return {}
        try:
            return self.client.json(response, step=step)
        except ParsingFailure:
            return {"raw": response.text[:1000]}

    @staticmethod
    def _extract_user(payload: dict[str, Any]) -> dict[str, Any] | None:
        user = payload.get("user")
        if isinstance(user, dict):
            return user
        data = payload.get("data")
        if isinstance(data, dict) and isinstance(data.get("user"), dict):
            return data["user"]
        return None

    @staticmethod
    def _has_error(payload: dict[str, Any]) -> bool:
        return bool(payload.get("error") or payload.get("errors") or payload.get("message") == "error")

    @staticmethod
    def _signup_response_has_identity(payload: dict[str, Any], email: str) -> bool:
        haystack = str(payload).lower()
        return (
            email.lower() in haystack
            or payload.get("verification_sent") is True
            or any(key in payload for key in ("id", "user", "data"))
        )

    @staticmethod
    def _verification_response_successful(payload: dict[str, Any]) -> bool:
        truthy_keys = ("verified", "success", "ok", "emailVerified")
        return any(payload.get(key) is True for key in truthy_keys) or "verified" in str(payload).lower()

    @staticmethod
    def _location_name(location: dict[str, Any] | None) -> str:
        if not location:
            return ""
        name = str(location.get("name") or "").strip()
        admin1 = str(location.get("admin1") or "").strip()
        if name and admin1:
            return f"{name}, {admin1}"
        return name

    @staticmethod
    def _country_code(location: dict[str, Any] | None, *, fallback: str) -> str:
        if location and location.get("country_code"):
            return str(location["country_code"]).upper()
        fallback = fallback.upper()
        return fallback if len(fallback) == 2 else "US"

    @staticmethod
    def _location_geo_point(location: dict[str, Any] | None) -> dict[str, float] | None:
        if not location:
            return None
        coordinates = location.get("coordinates")
        if not isinstance(coordinates, dict):
            return None
        lat = coordinates.get("lat")
        lon = coordinates.get("lon")
        if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
            return {"lat": float(lat), "lon": float(lon)}
        return None
