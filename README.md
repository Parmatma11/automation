# BeBee Automation Framework

Production-style Python automation framework for BeBee account workflows.

## Features

- Single account login
- Signup workflow with email verification and optional profile photo upload
- Email verification polling through IMAP
- Batch login from CSV
- Configurable parallel execution with `ThreadPoolExecutor`
- Persistent `requests.Session` cookies
- Centralized retries, timeouts, headers, user agents, and proxy support
- Structured console and rotating-file logs
- Typed workflow exceptions with step context
- Thread-safe CSV result writing

## Install

```bash
cd bebee_automation
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
```

## Environment Variables

Common settings:

```text
BEBEE_REQUEST_TIMEOUT=30
BEBEE_RETRY_TOTAL=3
BEBEE_RETRY_BACKOFF=0.5
BEBEE_MAX_WORKERS=5
BEBEE_USER_AGENT=Mozilla/5.0 ...
BEBEE_LOG_LEVEL=INFO
BEBEE_LOG_FILE=logs/automation.log
BEBEE_SUCCESSFUL_ACCOUNTS_CSV=output/successful_accounts.csv
BEBEE_DEFAULT_PHOTO=C:\path\to\photo.jpg
```

Email verification requires IMAP:

```text
BEBEE_IMAP_HOST=imap.example.com
BEBEE_IMAP_PORT=993
BEBEE_IMAP_USER=inbox@example.com
BEBEE_IMAP_PASSWORD=app-password
BEBEE_IMAP_MAILBOX=INBOX
BEBEE_EMAIL_TIMEOUT=180
BEBEE_EMAIL_POLL_INTERVAL=5
BEBEE_EMAIL_SENDER_FILTER=bebee
BEBEE_EMAIL_SUBJECT_FILTER=verify
```

## CLI Usage

Single login:

```bash
python main.py login --email test@test.com --password pass123
```

Batch login:

```bash
python main.py batch-login --input input/accounts.csv --output output/results.csv --workers 5
```

Batch login with proxies:

```bash
python main.py batch-login --input input/accounts.csv --output output/results.csv --workers 5 --proxy-file proxies.txt
```

Single signup:

```bash
python main.py signup --email test@test.com --password pass123 --first-name Test --last-name User --location Brazil
```

Browser-assisted Gmail/Google signup:

```bash
python main.py google-signup --email yourgmail@gmail.com --first-name Test --last-name User --password "Password123" --location "New York" --timeout 300
```

This opens a visible Chromium browser, prefills the BeBee-side signup fields, selects the location, clicks BeBee's Google signup option, and waits while you complete Google authentication manually. The password is only a BeBee-side prefill when those fields are visible; it does not automate your Google password, captcha, or 2FA.

Use your real local Chrome profile:

```bash
python main.py google-signup --email yourgmail@gmail.com --first-name Test --last-name User --password "Password123" --location "New York" --timeout 300 --use-chrome-profile --chrome-profile-directory "Default"
```

Close normal Chrome windows first if Chrome says the profile is already in use. For another profile, use `"Profile 1"` or the matching folder name under `%LOCALAPPDATA%\Google\Chrome\User Data`.

## CSV Formats

Input CSV:

```csv
email,password
test1@example.com,pass123
test2@example.com,pass456
```

Output CSV:

```csv
email,password,success_status,error_reason
test1@example.com,pass123,success,
test2@example.com,pass456,failed,CSRF token missing (step=login.fetch_csrf)
```

## Logging

Log records include timestamp, level, worker/thread name, workflow step, and detailed message:

```text
[2026-05-16 14:22:11] [INFO] [worker_0] [login.start] Login started: test@example.com
[2026-05-16 14:22:15] [SUCCESS] [worker_0] [login.complete] Login successful: test@example.com
[2026-05-16 14:22:18] [ERROR] [worker_0] [login.fetch_csrf] CSRF token missing
```

## Notes

See:

- `docs/architecture.md`
- `docs/workflow.md`

Use this framework only for accounts and systems you are authorized to automate. It does not bypass captchas, rate limits, anti-abuse controls, or platform policy requirements.
