"""Optional SMTP Email Alerting Service (pure Python stdlib, production-safe).

If SMTP_ENABLED is False or SMTP_HOST is blank, calls return False cleanly without raising,
so financial transactions are never blocked by email transport availability.
"""
from email.message import EmailMessage
import logging
import smtplib
from typing import Optional

from app.core.config import settings

logger = logging.getLogger(__name__)


def send_email_alert(
    to_email: str,
    subject: str,
    body_text: str,
    *,
    body_html: Optional[str] = None,
) -> bool:
    """Send an operational/financial alert email if SMTP is enabled and configured."""
    if not settings.SMTP_ENABLED or not settings.SMTP_HOST or not to_email:
        return False

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = settings.SMTP_FROM_EMAIL or settings.SMTP_USERNAME or "noreply@alakkad-media.com"
    msg["To"] = to_email
    msg.set_content(body_text, subtype="plain", charset="utf-8")
    if body_html:
        msg.add_alternative(body_html, subtype="html", charset="utf-8")

    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
            if settings.SMTP_USE_TLS:
                server.starttls()
            if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            server.send_message(msg)
        return True
    except Exception as exc:  # pragma: no cover - defensive runtime safeguard
        logger.warning("SMTP alert delivery skipped/failed for %s: %s", to_email, exc)
        return False
