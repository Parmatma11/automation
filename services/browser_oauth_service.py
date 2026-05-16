"""Browser-assisted OAuth signup service.

This module intentionally does not automate Google credentials. It opens a
headed browser, starts BeBee's Google OAuth flow, and waits for the user to
complete Google authentication manually.
"""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any

from config.settings import Settings
from core.exceptions import SignupFailure
from utils.helpers import ensure_parent


class BrowserOAuthService:
    """Runs a manual-completion Google OAuth flow in Playwright."""

    google_selectors = (
        "button:has-text('Google')",
        "a:has-text('Google')",
        "[data-provider='google']",
        "text=/continue with google/i",
        "text=/sign up with google/i",
    )

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def run_google_signup(
        self,
        *,
        expected_email: str,
        first_name: str,
        last_name: str,
        password: str,
        location: str,
        timeout_seconds: int,
        storage_state_path: Path | None = None,
        use_chrome_profile: bool = False,
        chrome_user_data_dir: Path | None = None,
        chrome_profile_directory: str = "Default",
    ) -> dict[str, Any]:
        """Open BeBee signup, click Google, and wait for an authenticated session."""

        step = "google_signup.browser"
        try:
            from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise SignupFailure(
                "Playwright is not installed. Run: pip install -r requirements.txt; playwright install chromium",
                step=step,
                context={"missing_package": "playwright"},
            ) from exc

        with sync_playwright() as playwright:
            browser = None
            context = None
            try:
                if use_chrome_profile:
                    context = self._launch_real_chrome_profile(
                        playwright,
                        chrome_user_data_dir=chrome_user_data_dir,
                        chrome_profile_directory=chrome_profile_directory,
                    )
                else:
                    browser = playwright.chromium.launch(headless=False, slow_mo=100)
                    context = browser.new_context()
                page = context.pages[0] if context.pages else context.new_page()
                page.goto("https://bebee.com/auth/register", wait_until="domcontentloaded", timeout=60_000)
                try:
                    page.wait_for_load_state("networkidle", timeout=15_000)
                except Exception:
                    pass
                self._prepare_register_form(
                    page,
                    expected_email=expected_email,
                    first_name=first_name,
                    last_name=last_name,
                    password=password,
                    location=location,
                )
                self._click_google_button(page, PlaywrightTimeoutError)
                session = self._wait_for_authenticated_session(page, expected_email, timeout_seconds)
                if storage_state_path:
                    ensure_parent(storage_state_path)
                    context.storage_state(path=str(storage_state_path))
                return session
            finally:
                if context:
                    context.close()
                if browser:
                    browser.close()

    def _launch_real_chrome_profile(
        self,
        playwright: Any,
        *,
        chrome_user_data_dir: Path | None,
        chrome_profile_directory: str,
    ) -> Any:
        user_data_dir = chrome_user_data_dir or self._default_chrome_user_data_dir()
        if not user_data_dir.exists():
            raise SignupFailure(
                "Chrome user data directory not found",
                step="google_signup.chrome_profile",
                context={"chrome_user_data_dir": str(user_data_dir)},
            )
        args = []
        if chrome_profile_directory:
            args.append(f"--profile-directory={chrome_profile_directory}")
        try:
            return playwright.chromium.launch_persistent_context(
                user_data_dir=str(user_data_dir),
                channel="chrome",
                headless=False,
                slow_mo=100,
                args=args,
            )
        except Exception as exc:
            raise SignupFailure(
                "Could not open real Chrome profile. Close all Chrome windows, or pass a different --chrome-user-data-dir.",
                step="google_signup.chrome_profile",
                context={
                    "chrome_user_data_dir": str(user_data_dir),
                    "chrome_profile_directory": chrome_profile_directory,
                    "error": str(exc),
                },
            ) from exc

    @staticmethod
    def _default_chrome_user_data_dir() -> Path:
        local_app_data = os.getenv("LOCALAPPDATA")
        if local_app_data:
            return Path(local_app_data) / "Google" / "Chrome" / "User Data"
        return Path.home() / "AppData" / "Local" / "Google" / "Chrome" / "User Data"

    def _click_google_button(self, page: Any, timeout_error_type: type[Exception]) -> None:
        for selector in self.google_selectors:
            try:
                page.locator(selector).first.click(timeout=5_000)
                return
            except timeout_error_type:
                continue
        raise SignupFailure(
            "Could not find BeBee Google signup button",
            step="google_signup.click_google",
            context={"selectors": self.google_selectors, "url": page.url},
        )

    def _prepare_register_form(
        self,
        page: Any,
        *,
        expected_email: str,
        first_name: str,
        last_name: str,
        password: str,
        location: str,
    ) -> None:
        """Fill and verify BeBee-side register fields before OAuth."""

        page.locator("body").wait_for(state="visible", timeout=15_000)
        self._select_location(page, location)

        self._fill_required_field(
            page,
            field_name="first_name",
            selectors=("#firstName", "input[name='firstname']", "input[autocomplete='given-name']"),
            value=first_name,
        )
        self._fill_required_field(
            page,
            field_name="last_name",
            selectors=("#lastName", "input[name='lastname']", "input[autocomplete='family-name']"),
            value=last_name,
        )
        self._fill_required_field(
            page,
            field_name="email",
            selectors=("#reg-email", "input[name='email']", "input[type='email']"),
            value=expected_email,
        )
        if password:
            self._fill_required_field(
                page,
                field_name="password",
                selectors=("#reg-password", "input[name='password']", "input[type='password']"),
                value=password,
            )
            self._fill_required_field(
                page,
                field_name="confirm_password",
                selectors=("#confirmPassword", "input[name='confirmPassword']", "input[type='password'] >> nth=1"),
                value=password,
            )

    def _fill_required_field(self, page: Any, *, field_name: str, selectors: tuple[str, ...], value: str) -> None:
        if not value:
            return
        last_error = ""
        for selector in selectors:
            try:
                locator = page.locator(selector).first
                locator.wait_for(state="visible", timeout=7_000)
                if self._fill_and_verify(locator, value):
                    return
                last_error = f"value did not stick for selector {selector}"
            except Exception as exc:
                last_error = str(exc)
                continue
        raise SignupFailure(
            "Could not fill required BeBee signup field",
            step=f"google_signup.fill_{field_name}",
            context={"field": field_name, "selectors": selectors, "error": last_error},
        )

    @staticmethod
    def _fill_and_verify(locator: Any, value: str, *, blur: bool = True) -> bool:
        for _ in range(3):
            locator.scroll_into_view_if_needed(timeout=5_000)
            locator.click(timeout=5_000)
            locator.fill(value, timeout=5_000)
            if blur:
                locator.evaluate(
                    """element => {
                    element.dispatchEvent(new Event('input', { bubbles: true }));
                    element.dispatchEvent(new Event('change', { bubbles: true }));
                    element.dispatchEvent(new Event('blur', { bubbles: true }));
                    }"""
                )
            else:
                locator.evaluate(
                    """element => {
                    element.dispatchEvent(new Event('input', { bubbles: true }));
                    element.dispatchEvent(new Event('change', { bubbles: true }));
                    }"""
                )
            try:
                current_value = locator.input_value(timeout=2_000)
            except Exception:
                current_value = ""
            if current_value == value:
                return True
        return False

    def _select_location(self, page: Any, location: str) -> None:
        if not location:
            raise SignupFailure(
                "Location is required before Google OAuth signup",
                step="google_signup.fill_location",
                context={},
            )

        location_input = page.locator(
            "input[role='combobox'], input[placeholder*='City'], input[placeholder*='city'], "
            "input[placeholder*='region'], input[placeholder*='Location'], "
            "input[placeholder*='location']"
        ).first
        try:
            location_input.wait_for(state="visible", timeout=10_000)
            if not self._fill_and_verify(location_input, location, blur=False):
                raise SignupFailure(
                    "Location text did not stick in input",
                    step="google_signup.fill_location",
                    context={"location": location},
                )
            page.locator("[role='listbox']").first.wait_for(state="visible", timeout=8_000)
            if self._click_location_suggestion(page, location):
                self._verify_location_selected(page, location)
                return
            location_input.press("ArrowDown")
            location_input.press("Enter")
            page.wait_for_timeout(1_000)
            self._verify_location_selected(page, location)
        except Exception as exc:
            if isinstance(exc, SignupFailure):
                raise
            raise SignupFailure(
                "Could not select BeBee signup location",
                step="google_signup.fill_location",
                context={"location": location, "error": str(exc)},
            ) from exc

    @staticmethod
    def _click_location_suggestion(page: Any, location: str) -> bool:
        selectors = (
            f"[role='option']:has-text('{location}')",
            f"[cmdk-item]:has-text('{location}')",
            f"[data-radix-collection-item]:has-text('{location}')",
            "[role='option']",
            "[cmdk-item]",
            "[data-radix-collection-item]",
        )
        for selector in selectors:
            try:
                candidates = page.locator(selector)
                if candidates.count():
                    candidates.first.click(timeout=1_500)
                    return True
            except Exception:
                continue
        return False

    @staticmethod
    def _verify_location_selected(page: Any, location: str) -> None:
        page.wait_for_timeout(750)
        location_input = page.locator(
            "input[role='combobox'], input[placeholder*='City'], input[placeholder*='city'], "
            "input[placeholder*='region'], input[placeholder*='Location'], "
            "input[placeholder*='location']"
        ).first
        current_value = location_input.input_value(timeout=2_000).strip()
        if not current_value:
            raise SignupFailure(
                "Location input is empty after selection",
                step="google_signup.verify_location",
                context={"requested_location": location},
            )

    def _wait_for_authenticated_session(self, page: Any, expected_email: str, timeout_seconds: int) -> dict[str, Any]:
        deadline = time.monotonic() + timeout_seconds
        last_payload: dict[str, Any] | None = None
        while time.monotonic() < deadline:
            try:
                response = page.request.get(self.settings.urls.session, timeout=10_000)
                if response.ok:
                    payload = response.json()
                    last_payload = payload if isinstance(payload, dict) else {"raw": payload}
                    user = self._extract_user(last_payload)
                    if user:
                        returned_email = str(user.get("email") or "").strip().lower()
                        if returned_email and returned_email != expected_email.lower():
                            raise SignupFailure(
                                "Google OAuth completed with a different account",
                                step="google_signup.validate_session",
                                context={"expected_email": expected_email, "returned_email": returned_email},
                            )
                        return last_payload
            except SignupFailure:
                raise
            except Exception:
                pass
            page.wait_for_timeout(2_000)

        raise SignupFailure(
            "Timed out waiting for Google OAuth signup to finish",
            step="google_signup.wait_for_session",
            context={"expected_email": expected_email, "last_session_payload": last_payload},
        )

    @staticmethod
    def _extract_user(payload: dict[str, Any]) -> dict[str, Any] | None:
        user = payload.get("user")
        if isinstance(user, dict):
            return user
        data = payload.get("data")
        if isinstance(data, dict) and isinstance(data.get("user"), dict):
            return data["user"]
        return None
