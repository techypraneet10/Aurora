"""
Cryptographic Action Tokens & SMTP Email Delivery for AURORA Auth Gateway.
Never logs tokens or simulates successful email delivery when SMTP is unconfigured.
"""
import hashlib
import secrets
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Any, Dict, Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.auth import AuthActionToken


def hash_action_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def is_smtp_configured() -> bool:
    s = get_settings()
    return bool(s.SMTP_HOST and s.SMTP_HOST.strip())


async def issue_action_token(
    db: AsyncSession,
    *,
    user_id: str,
    purpose: str,
    ttl_minutes: int = 30,
) -> str:
    # Invalidate prior unused tokens for the same user & purpose
    now = datetime.now(timezone.utc)
    await db.execute(
        update(AuthActionToken)
        .where(
            AuthActionToken.user_id == user_id,
            AuthActionToken.purpose == purpose,
            AuthActionToken.used_at.is_(None),
        )
        .values(used_at=now)
    )
    raw_token = secrets.token_urlsafe(32)
    db.add(
        AuthActionToken(
            user_id=user_id,
            purpose=purpose,
            token_hash=hash_action_token(raw_token),
            expires_at=now + timedelta(minutes=ttl_minutes),
        )
    )
    return raw_token


async def consume_action_token(
    db: AsyncSession,
    *,
    raw_token: str,
    purpose: str,
) -> Optional[AuthActionToken]:
    now = datetime.now(timezone.utc)
    th = hash_action_token(raw_token)
    res = await db.execute(
        select(AuthActionToken).where(
            AuthActionToken.token_hash == th,
            AuthActionToken.purpose == purpose,
        )
    )
    rec = res.scalar_one_or_none()
    if not rec:
        return None
    if rec.used_at is not None:
        return None
    exp = rec.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp <= now:
        return None
    rec.used_at = now
    return rec


def send_auth_email(*, to_email: str, subject: str, text_body: str) -> Dict[str, Any]:
    """
    Sends transactional auth email over configured SMTP.
    Never simulates delivery when SMTP_HOST is not configured.
    """
    s = get_settings()
    if not is_smtp_configured():
        return {"delivered": False, "reason": "smtp_not_configured"}

    msg = EmailMessage()
    msg["From"] = s.SMTP_FROM_EMAIL
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(text_body)

    try:
        with smtplib.SMTP(str(s.SMTP_HOST), s.SMTP_PORT, timeout=10) as server:
            if s.SMTP_USE_TLS:
                server.starttls()
            if s.SMTP_USERNAME and s.SMTP_PASSWORD:
                server.login(s.SMTP_USERNAME, s.SMTP_PASSWORD)
            server.send_message(msg)
        return {"delivered": True, "reason": "smtp_sent"}
    except Exception as exc:
        return {"delivered": False, "reason": f"smtp_error:{type(exc).__name__}"}
