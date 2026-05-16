"""CLI entry point for the BeBee automation framework."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from batch.batch_login import BatchLoginRunner
from config.logging_config import setup_logging
from config.settings import settings
from core.session_manager import SessionManager
from models.account import LoginCredentials, SignupProfile
from workflows.login_flow import LoginWorkflow
from workflows.signup_flow import SignupWorkflow
from core.logger import get_logger


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="BeBee automation CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    login_parser = subparsers.add_parser("login", help="Run a single account login")
    login_parser.add_argument("--email", required=True, help="Account email")
    login_parser.add_argument("--password", required=True, help="Account password")
    login_parser.add_argument("--proxy", help="Optional single proxy URL")

    batch_parser = subparsers.add_parser("batch-login", help="Run login for accounts from CSV")
    batch_parser.add_argument("--input", required=True, type=Path, help="Input CSV with email,password columns")
    batch_parser.add_argument("--output", required=True, type=Path, help="Output result CSV")
    batch_parser.add_argument("--workers", type=int, default=settings.max_workers, help="Max worker threads")
    batch_parser.add_argument("--proxy-file", type=Path, help="Optional proxy file")

    signup_parser = subparsers.add_parser("signup", help="Run a single account signup")
    signup_parser.add_argument("--email", required=True)
    signup_parser.add_argument("--password", required=True)
    signup_parser.add_argument("--first-name", required=True)
    signup_parser.add_argument("--last-name", required=True)
    signup_parser.add_argument("--headline", default="")
    signup_parser.add_argument("--location", default="Brazil")
    signup_parser.add_argument("--locale", default="en")
    signup_parser.add_argument("--photo", type=Path)
    signup_parser.add_argument("--proxy", help="Optional single proxy URL")

    google_signup_parser = subparsers.add_parser(
        "google-signup",
        help="Run browser-assisted BeBee signup through Google OAuth",
    )
    google_signup_parser.add_argument("--email", required=True, help="Expected Gmail/Google account email")
    google_signup_parser.add_argument("--first-name", required=True, help="First name to prefill on BeBee")
    google_signup_parser.add_argument("--last-name", required=True, help="Last name to prefill on BeBee")
    google_signup_parser.add_argument(
        "--password",
        default="",
        help="Optional BeBee-side password prefill; not used for Google authentication",
    )
    google_signup_parser.add_argument("--location", default="New York", help="Location to select before Google OAuth")
    google_signup_parser.add_argument(
        "--timeout",
        type=int,
        default=300,
        help="Seconds to wait while you complete Google login manually",
    )
    google_signup_parser.add_argument(
        "--output",
        type=Path,
        default=Path("output/google_signup_results.csv"),
        help="CSV file for Google signup result",
    )
    google_signup_parser.add_argument(
        "--storage-state",
        type=Path,
        default=Path("output/google_signup_state.json"),
        help="Optional Playwright storage-state JSON after successful signup",
    )
    google_signup_parser.add_argument(
        "--use-chrome-profile",
        action="store_true",
        help="Open installed Chrome with a real local Chrome profile",
    )
    google_signup_parser.add_argument(
        "--chrome-user-data-dir",
        type=Path,
        help="Chrome User Data directory. Defaults to %%LOCALAPPDATA%%\\Google\\Chrome\\User Data",
    )
    google_signup_parser.add_argument(
        "--chrome-profile-directory",
        default="Default",
        help="Chrome profile directory name, such as Default or Profile 1",
    )

    return parser


def _proxy_arg(proxy: str | None) -> dict[str, str] | None:
    if not proxy:
        return None
    normalized = proxy if "://" in proxy else f"http://{proxy}"
    return {"http": normalized, "https": normalized}


def main(argv: list[str] | None = None) -> int:
    settings.ensure_directories()
    setup_logging(settings.log_file, settings.log_level)
    logger = get_logger("bebee_automation")

    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "login":
        workflow = LoginWorkflow(settings, SessionManager(settings), logger)
        result = workflow.run(LoginCredentials(args.email, args.password), proxies=_proxy_arg(args.proxy))
        print(f"{result.workflow}: {result.email} -> {result.status_label}")
        if result.error_reason:
            print(f"error: {result.error_reason}")
        return 0 if result.success_status else 1

    if args.command == "batch-login":
        runner = BatchLoginRunner(settings, logger)
        results = runner.run(
            input_path=args.input,
            output_path=args.output,
            workers=args.workers,
            proxy_file=args.proxy_file,
        )
        failed = sum(1 for result in results if not result.success_status)
        print(f"batch-login complete: total={len(results)} failed={failed} output={args.output}")
        return 0 if failed == 0 else 1

    if args.command == "signup":
        workflow = SignupWorkflow(settings, SessionManager(settings), logger)
        result = workflow.run(
            SignupProfile(
                email=args.email,
                password=args.password,
                first_name=args.first_name,
                last_name=args.last_name,
                headline=args.headline,
                location_query=args.location,
                locale=args.locale,
                photo_path=args.photo,
            ),
            proxies=_proxy_arg(args.proxy),
        )
        print(f"{result.workflow}: {result.email} -> {result.status_label}")
        if result.error_reason:
            print(f"error: {result.error_reason}")
        return 0 if result.success_status else 1

    if args.command == "google-signup":
        from workflows.google_signup_flow import GoogleSignupWorkflow

        workflow = GoogleSignupWorkflow(settings, logger)
        result = workflow.run(
            email=args.email,
            first_name=args.first_name,
            last_name=args.last_name,
            password=args.password,
            location=args.location,
            timeout_seconds=args.timeout,
            output_path=args.output,
            storage_state_path=args.storage_state,
            use_chrome_profile=args.use_chrome_profile,
            chrome_user_data_dir=args.chrome_user_data_dir,
            chrome_profile_directory=args.chrome_profile_directory,
        )
        print(f"{result.workflow}: {result.email} -> {result.status_label}")
        if result.error_reason:
            print(f"error: {result.error_reason}")
        else:
            print(f"output: {args.output}")
            print(f"storage-state: {args.storage_state}")
        return 0 if result.success_status else 1

    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
