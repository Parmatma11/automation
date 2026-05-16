# Workflow Note

## Signup Flow

1. Initialize session
   - Code: `SessionManager.create_session`
   - Purpose: create one `requests.Session` with persistent cookies, shared headers, retry adapter, timeout enforcement through `RequestClient`, optional proxy config, and configured user agent.

2. Startup requests
   - `GET https://bebee.com/`
   - `GET https://bebee.com/br`
   - `GET https://bebee.com/api/auth/session`
   - Purpose: prime cookies, CDN/app state, locale behavior, and unauthenticated session state.

3. Fetch dynamic location
   - `GET https://bebee.com/api/search/locations?q=<query>`
   - Purpose: avoid hardcoding location IDs. The first returned location object is passed into signup.

4. Create account
   - `POST https://bebee.com/api/users`
   - Payload: `firstname`, `lastname`, `email`, `password`, `interface_lang`, `country`, `location_name`, optional `location_geo_point`, `profile_type`, and optional headline.
   - Success detection: response must not contain error fields and must include either the target email or account identity fields such as `id`, `user`, or `data`.

5. Wait for verification email
   - Code: `EmailService.wait_for_verification_token`
   - Transport: IMAP, configured through `BEBEE_IMAP_*` environment variables.
   - Behavior: poll until timeout, search likely BeBee verification messages, parse text/html bodies.

6. Extract verification link or token
   - Code: `EmailService.extract_verification_token`
   - Accepted data: verification URL containing `verify-email` or a token query parameter such as `token`, `verificationToken`, or `verifyToken`.
   - Failure handling: raises `ParsingFailure` if no usable link/token is present.

7. Verify account
   - `POST https://bebee.com/api/auth/verify-email`
   - Payload: `{ "token": "<token>" }` or `{ "url": "<verification-url>" }`
   - Success detection: response must not contain error fields and should include a positive field such as `verified`, `success`, `ok`, or `emailVerified`.

8. Validate authenticated account state
   - `GET https://bebee.com/api/auth/csrf`
   - `POST https://bebee.com/api/auth/callback/credentials`
   - `GET https://bebee.com/api/auth/session`
   - Purpose: perform a real login after verification and confirm the account can authenticate.
   - Success detection: authenticated session endpoint returns a user object, returned email matches the signup email when present, and an auth/session cookie exists.

9. Upload profile photo
   - `POST https://bebee.com/api/upload/photo`
   - Payload: multipart form-data file field.
   - Success detection: no error field and non-error status.

10. Store successful credentials
    - Output: `output/successful_accounts.csv` by default.
    - Columns: `email,password`.

## Login Flow

1. Initialize session
   - Code: `SessionManager.create_session`
   - Purpose: isolate cookies per account and apply proxies/user agent consistently.

2. Load login page
   - `GET https://bebee.com/auth/login`
   - Purpose: prime login cookies and app state.

3. Fetch unauthenticated session
   - `GET https://bebee.com/api/auth/session`
   - Purpose: observe current auth state before credential submission.

4. Fetch CSRF token
   - `GET https://bebee.com/api/auth/csrf`
   - Expected response: JSON with `csrfToken`, `csrf`, or `token`.
   - Failure handling: missing token raises `ParsingFailure`.

5. Submit credentials
   - `POST https://bebee.com/api/auth/callback/credentials`
   - Payload: `email`, `password`, `csrfToken`, `callbackUrl`, and `json=true`.
   - Failure handling: 400/401/403, returned `error`, or malformed response raises `LoginFailure`.

6. Validate authenticated session
   - `GET https://bebee.com/api/auth/session`
   - Success detection:
     - JSON contains a `user` object.
     - User email matches the requested email when the API returns email.
     - Session contains an auth-like cookie name such as `next-auth.session-token`, `__Secure-next-auth.session-token`, `bebee`, or `session`.

## Important Cookies

- `next-auth.session-token`: common NextAuth session cookie for non-secure local or non-HTTPS contexts.
- `__Secure-next-auth.session-token`: common secure NextAuth session cookie.
- CSRF-related cookies: often paired with `/api/auth/csrf` and credential callback validation.
- Locale/CDN cookies: may be set by `/` or `/br` startup requests and can influence app behavior.

The framework does not hardcode cookie values. It keeps all cookies inside the account-specific `requests.Session`.

## Important Tokens

- CSRF token from `https://bebee.com/api/auth/csrf`.
- Verification token or link from the recipient inbox.
- Session token stored as an HTTP cookie after successful authentication.

Tokens are read dynamically at runtime and are never hardcoded.

## CSRF Handling

The login workflow fetches CSRF immediately before submitting credentials. The token is sent to the credentials callback as `csrfToken` together with the email/password form body. If the token is absent or blank, the workflow stops before credential submission.

## Email Verification Process

The IMAP service logs in to the configured mailbox, searches for likely verification emails, extracts text/plain and text/html content, parses a verification link or token, submits it to the verification endpoint, and validates the response body. Timeout, invalid token, and parsing failures are distinct error paths.

## Success Detection Logic

The framework never treats HTTP 200 alone as success.

Login success requires:

- credential callback did not return an error
- `/api/auth/session` returns authenticated user data
- returned email matches when available
    - session has an auth-like cookie

## Google/Gmail Signup Flow

Gmail addresses are rejected by the email/password signup endpoint with `google_auth_required` and `gmail_requires_google_auth`. For those accounts, use the browser-assisted OAuth command:

```bash
python main.py google-signup --email yourgmail@gmail.com --first-name Test --last-name User --password "Password123" --location "New York" --timeout 300
```

Sequence:

1. Open a headed Playwright Chromium browser.
   - URL: `https://bebee.com/auth/register`

2. Prefill BeBee-side signup fields.
   - Fields: location, first name, last name, email, password, and confirm password when visible.
   - The location suggestion is selected before OAuth because BeBee validates location before starting provider signup.

3. Click BeBee's Google signup button.
   - The script only initiates the OAuth flow.
   - The user completes Google authentication manually in the browser.

4. Poll authenticated BeBee session.
   - URL: `https://bebee.com/api/auth/session`
   - Success detection: response contains a `user` object, and returned email matches the expected Gmail address when present.

5. Persist result.
   - Default result CSV: `output/google_signup_results.csv`
   - Default Playwright storage state: `output/google_signup_state.json`

This flow intentionally does not automate Google passwords, captcha, or 2FA.

To reuse the user's real Chrome cookies/session, pass `--use-chrome-profile`. By default the automation opens installed Chrome with `%LOCALAPPDATA%\Google\Chrome\User Data` and `--chrome-profile-directory "Default"`. Chrome may refuse to start if that profile is already open in another Chrome process.

Signup success requires:

- account creation response includes account identity evidence
- verification endpoint confirms verification
- follow-up login validates authenticated user state
- optional photo upload returns no API error
- credentials are persisted only after all required validation passes
