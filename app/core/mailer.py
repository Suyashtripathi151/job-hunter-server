"""Outbound transactional email.

Stubbed: logs the message instead of sending it, so the signup/
verification flow works end-to-end before real SMTP/API credentials
are wired in. Swap the body of send_email for an smtplib call or a
provider API (SendGrid/Postmark/Resend) once those credentials exist -
callers only depend on send_email/send_verification_email, not on how
delivery happens.
"""

from __future__ import annotations

import logging

logger = logging.getLogger("app.mailer")
logger.setLevel(logging.INFO)
if not logger.handlers:
    # uvicorn doesn't configure the root/"app" logger tree, so without
    # its own handler+level this INFO log is silently dropped - and
    # since sending is stubbed, that log line IS the delivery mechanism.
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("[mailer] %(message)s"))
    logger.addHandler(_handler)
    logger.propagate = False


def send_email(to: str, subject: str, body: str) -> None:
    logger.info("EMAIL to=%s subject=%r\n%s", to, subject, body)


def send_verification_email(to: str, verify_link: str) -> None:
    send_email(
        to,
        "Verify your Job Hunter account",
        "Welcome to Job Hunter!\n\n"
        f"Verify your email to activate your account:\n{verify_link}\n\n"
        "This link expires in 24 hours. If you didn't sign up, you can ignore this email.",
    )
