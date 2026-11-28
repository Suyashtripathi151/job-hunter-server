"""Outbound transactional email, sent via Brevo's transactional API.

Every call is logged first regardless of delivery (see the module-level
logger below) - callers only depend on send_email/send_verification_email,
not on how delivery happens. When BREVO_API_KEY isn't set (e.g. in dev/
tests), that log line is the only "delivery" that happens.
"""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request

from app.core.config import settings

logger = logging.getLogger("app.mailer")
logger.setLevel(logging.INFO)
if not logger.handlers:
    # uvicorn doesn't configure the root/"app" logger tree, so without
    # its own handler+level this INFO log is silently dropped - and
    # when BREVO_API_KEY isn't set, that log line IS the delivery
    # mechanism (and what tests/test_auth.py reads the token from).
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("[mailer] %(message)s"))
    logger.addHandler(_handler)
    logger.propagate = False

BREVO_ENDPOINT = "https://api.brevo.com/v3/smtp/email"


def _send_via_brevo(to: str, subject: str, body: str) -> None:
    payload = {
        "sender": {"name": settings.brevo_sender_name, "email": settings.brevo_sender_email},
        "to": [{"email": to}],
        "subject": subject,
        "textContent": body,
    }
    request = urllib.request.Request(
        BREVO_ENDPOINT,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "api-key": settings.brevo_api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        response.read()


def send_email(to: str, subject: str, body: str) -> None:
    if not settings.brevo_api_key:
        # Dev/test: the log line IS the delivery, so include the body.
        logger.info("EMAIL to=%s subject=%r\n%s", to, subject, body)
        return
    # Real delivery: never log the body - it carries single-use
    # verification links that would let anyone with log access
    # verify (or later, reset) someone else's account.
    logger.info("EMAIL to=%s subject=%r (sent via Brevo)", to, subject)
    try:
        _send_via_brevo(to, subject, body)
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError):
        logger.exception("Brevo send failed for %s", to)


def send_verification_email(to: str, verify_link: str) -> None:
    send_email(
        to,
        "Verify your Job Hunter account",
        "Welcome to Job Hunter!\n\n"
        f"Verify your email to activate your account:\n{verify_link}\n\n"
        "This link expires in 24 hours. If you didn't sign up, you can ignore this email.",
    )
