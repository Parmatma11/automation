# Architecture Note

## Project Layout

```text
bebee_automation/
├── main.py
├── requirements.txt
├── README.md
├── config/
│   ├── settings.py
│   └── logging_config.py
├── core/
│   ├── session_manager.py
│   ├── proxy_manager.py
│   ├── request_client.py
│   ├── csv_manager.py
│   ├── logger.py
│   └── exceptions.py
├── workflows/
│   ├── signup_flow.py
│   ├── login_flow.py
│   └── email_verification.py
├── services/
│   ├── auth_service.py
│   ├── location_service.py
│   ├── upload_service.py
│   └── email_service.py
├── batch/
│   ├── batch_login.py
│   └── worker_pool.py
├── models/
│   ├── account.py
│   └── result.py
├── utils/
│   ├── helpers.py
│   ├── retry.py
│   └── validators.py
├── input/
├── output/
└── logs/
```

## Responsibilities

`config/` owns runtime configuration and logging setup. Settings are read from environment variables with conservative defaults.

`core/` owns reusable infrastructure: session creation, retry-enabled HTTP adapters, request errors, proxy allocation, CSV reading/writing, and logging helpers.

`services/` owns BeBee-specific API operations. These modules know URLs and payloads, but they do not orchestrate full workflows.

`workflows/` owns business flow ordering: startup, token fetching, credential submission, verification, upload, and success validation.

`services/browser_oauth_service.py` and `workflows/google_signup_flow.py` provide a browser-assisted Google OAuth fallback for Gmail accounts. The flow is manual-completion: it opens Playwright Chromium, starts Google OAuth, waits for the user to finish, and validates BeBee session state.

`batch/` owns concurrency and result persistence. It creates one workflow execution per account and writes output through a lock-protected CSV writer.

`models/` contains dataclasses passed between layers.

## Debuggability

Every exception includes:

- typed class, such as `LoginFailure` or `VerificationFailure`
- failed workflow step, such as `login.fetch_csrf`
- context dictionary with payload previews, status codes, or filenames

Logs repeat the same step value, so a failure can be traced from CLI output to the exact service call.

## Assumptions

- BeBee uses a NextAuth-like credentials login flow.
- `/api/auth/csrf` returns a JSON CSRF token field such as `csrfToken`.
- `/api/auth/session` returns a JSON object with a `user` object after authentication.
- `/api/users` accepts the current register form fields: `firstname`, `lastname`, `email`, `password`, `interface_lang`, `country`, `location_name`, optional `location_geo_point`, and `profile_type`.
- Email verification can be completed by submitting either a token or URL to `/api/auth/verify-email`.
- The profile upload endpoint accepts multipart form data with a `file` field.
- Gmail addresses require Google OAuth and cannot be created through the email/password `/api/users` path.

These assumptions are isolated in `services/`, so endpoint or payload drift can be fixed without rewriting batch or workflow code.

## Known Risks

- Public web endpoints may change payload shape, required headers, CSRF behavior, or verification semantics.
- Signup may require captcha, JavaScript-only checks, device attestation, rate limits, or other platform protections that this framework intentionally does not bypass.
- Google OAuth signup requires manual user completion in a visible browser.
- Proxy quality directly affects reliability and may introduce account risk.
- IMAP search behavior varies between email providers.
- Batch execution against a live service must respect platform terms, rate limits, and authorization boundaries.

## Future Improvements

- Rotating proxies with health checks and cooldowns
- Captcha solving through an approved human-in-the-loop or platform-sanctioned provider
- Async HTTP migration using `httpx` or `aiohttp`
- Redis queues for distributed batch execution
- Playwright fallback for JavaScript-only flows
- Docker support with mounted `input/`, `output/`, and `logs/`
- Metrics export for Prometheus or OpenTelemetry
- Encrypted credential storage for batch input and successful signup output
