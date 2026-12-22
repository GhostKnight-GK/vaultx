"""Time-limited, single-use password recovery links, plus owner notifications."""

import hashlib
import secrets
import smtplib
import threading
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage

from flask import current_app

from ..database import security, users

LIFETIME = timedelta(minutes=30)


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def request_reset(email: str) -> None:
    user = users.find_by_identifier(email) if "@" in email else None
    if not user:
        return
    token = secrets.token_urlsafe(32)
    security.replace_token(user["_id"], _digest(token), LIFETIME)
    link = f"{current_app.config['APP_BASE_URL']}/reset_password/{token}"
    send_mail(user["email"], "Reset your VaultX password",
              f"Use this link within 30 minutes. It works once.\n\n{link}\n\n"
              "If you did not ask for it, you can ignore this message.")


def token_is_valid(token: str) -> bool:
    return security.find_token(_digest(token)) is not None


def claim(token: str):
    """Use up the token and return its user, or None."""
    record = security.claim_token(_digest(token))
    return users.get(record["user_id"]) if record else None


def send_mail(to: str, subject: str, body: str) -> None:
    config = dict(current_app.config)
    logger = current_app.logger
    if not config["SMTP_HOST"]:
        # Local development: no mail server, so the message is written to a private file.
        outbox = config["OUTBOX_FILE"]
        outbox.parent.mkdir(parents=True, exist_ok=True)
        with outbox.open("a", encoding="utf-8") as stream:
            stream.write(f"--- {datetime.now(UTC):%Y-%m-%d %H:%M} UTC\n"
                         f"To: {to}\nSubject: {subject}\n\n{body}\n\n")
        return

    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = config["MAIL_FROM"], to, subject
    message.set_content(body)

    def deliver():
        try:
            with smtplib.SMTP(config["SMTP_HOST"], config["SMTP_PORT"], timeout=15) as smtp:
                smtp.starttls()
                if config["SMTP_USER"]:
                    smtp.login(config["SMTP_USER"], config["SMTP_PASSWORD"])
                smtp.send_message(message)
        except (OSError, smtplib.SMTPException) as error:
            logger.error("Mail delivery failed: %s", type(error).__name__)

    # In the background, so response time does not reveal whether the account exists.
    threading.Thread(target=deliver, daemon=True).start()
