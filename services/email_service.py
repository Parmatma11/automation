"""Email verification polling and parsing."""

from __future__ import annotations

import imaplib
import re
import time
from email import message_from_bytes
from email.message import Message
from html import unescape
from urllib.parse import parse_qs, unquote, urlparse

from config.settings import EmailSettings
from core.exceptions import ParsingFailure, VerificationFailure


VERIFY_LINK_RE = re.compile(r"https?://[^\s\"'<>]+(?:verify-email|verify)[^\s\"'<>]*", re.IGNORECASE)
TOKEN_RE = re.compile(r"(?:token|verificationToken|verifyToken)=([A-Za-z0-9._~+-]+)", re.IGNORECASE)


class EmailService:
    """Polls an IMAP inbox and extracts verification links or tokens."""

    def __init__(self, settings: EmailSettings) -> None:
        self.settings = settings

    def wait_for_verification_token(self, recipient_email: str) -> str:
        step = "verification.poll_inbox"
        if not self.settings.configured:
            raise VerificationFailure(
                "IMAP settings are not configured",
                step=step,
                context={"required_env": ["BEBEE_IMAP_HOST", "BEBEE_IMAP_USER", "BEBEE_IMAP_PASSWORD"]},
            )

        deadline = time.monotonic() + self.settings.timeout_seconds
        last_error: Exception | None = None
        while time.monotonic() < deadline:
            try:
                token = self._find_token_once(recipient_email)
                if token:
                    return token
            except Exception as exc:  # IMAP servers often fail transiently.
                last_error = exc
            time.sleep(self.settings.poll_interval_seconds)

        raise VerificationFailure(
            "Timed out waiting for verification email",
            step=step,
            context={"recipient_email": recipient_email, "last_error": str(last_error) if last_error else ""},
        )

    def extract_verification_token(self, body: str) -> str:
        step = "verification.extract_token"
        text = unescape(unquote(body))
        link_match = VERIFY_LINK_RE.search(text)
        if link_match:
            link = link_match.group(0).rstrip(").,]")
            parsed = urlparse(link)
            query = parse_qs(parsed.query)
            for key in ("token", "verificationToken", "verifyToken"):
                if query.get(key):
                    return query[key][0]
            return link

        token_match = TOKEN_RE.search(text)
        if token_match:
            return token_match.group(1)

        raise ParsingFailure("Verification token/link not found", step=step, context={"body_preview": text[:500]})

    def _find_token_once(self, recipient_email: str) -> str | None:
        mailbox = self._connect()
        try:
            mailbox.select(self.settings.mailbox)
            criteria = self._search_criteria(recipient_email)
            status, ids_payload = mailbox.search(None, *criteria)
            if status != "OK" or not ids_payload or not ids_payload[0]:
                return None
            message_ids = ids_payload[0].split()[-10:]
            for message_id in reversed(message_ids):
                status, message_payload = mailbox.fetch(message_id, "(RFC822)")
                if status != "OK" or not message_payload:
                    continue
                for part in message_payload:
                    if not isinstance(part, tuple):
                        continue
                    message = message_from_bytes(part[1])
                    body = self._message_body(message)
                    try:
                        return self.extract_verification_token(body)
                    except ParsingFailure:
                        continue
            return None
        finally:
            try:
                mailbox.logout()
            except Exception:
                pass

    def _connect(self) -> imaplib.IMAP4:
        if self.settings.use_ssl:
            mailbox: imaplib.IMAP4 = imaplib.IMAP4_SSL(self.settings.imap_host, self.settings.imap_port)
        else:
            mailbox = imaplib.IMAP4(self.settings.imap_host, self.settings.imap_port)
        mailbox.login(self.settings.imap_user, self.settings.imap_password)
        return mailbox

    def _search_criteria(self, recipient_email: str) -> list[str]:
        criteria = ["ALL"]
        if self.settings.sender_filter:
            criteria.extend(["FROM", f'"{self.settings.sender_filter}"'])
        if self.settings.subject_filter:
            criteria.extend(["SUBJECT", f'"{self.settings.subject_filter}"'])
        if recipient_email:
            criteria.extend(["TO", f'"{recipient_email}"'])
        return criteria

    @staticmethod
    def _message_body(message: Message) -> str:
        parts: list[str] = []
        if message.is_multipart():
            for part in message.walk():
                content_type = part.get_content_type()
                if content_type not in {"text/plain", "text/html"}:
                    continue
                payload = part.get_payload(decode=True)
                if payload:
                    charset = part.get_content_charset() or "utf-8"
                    parts.append(payload.decode(charset, errors="replace"))
        else:
            payload = message.get_payload(decode=True)
            if payload:
                charset = message.get_content_charset() or "utf-8"
                parts.append(payload.decode(charset, errors="replace"))
        return "\n".join(parts)
