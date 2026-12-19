"""
Secure interactive password-reset CLI for existing AURORA user accounts.
Usage:
    python -m app.security.reset_password_cli --email user@example.com
Password is entered and confirmed privately via getpass (never echoed or logged).
"""
import argparse
import asyncio
import getpass
from datetime import datetime, timezone
from sqlalchemy import select, update

from app.database.session import AsyncSessionLocal
from app.models.auth import User, UserSession
from app.security.audit_service import record_security_event
from app.security.passwords import hash_password


async def reset_existing_user_password(email: str, new_password: str) -> dict:
    norm_email = email.strip().lower()
    pw_hash = hash_password(new_password)
    now = datetime.now(timezone.utc)

    async with AsyncSessionLocal() as db:
        user = (await db.execute(select(User).where(User.email == norm_email))).scalar_one_or_none()
        if not user:
            raise ValueError(f"No existing user found for {norm_email}. Refusing to create a duplicate account.")

        user.password_hash = pw_hash
        user.updated_at = now

        revoked_res = await db.execute(
            update(UserSession)
            .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
            .values(revoked_at=now, revoked_reason="admin_cli_password_reset")
        )

        await record_security_event(
            db,
            principal_id=user.id,
            action="auth:admin_cli_password_reset",
            resource_type="user",
            resource_id=user.id,
            verdict="allow",
        )
        await db.commit()
        return {
            "user_id": user.id,
            "email": user.email,
            "is_active": user.is_active,
            "email_verified": user.email_verified,
            "revoked_sessions": revoked_res.rowcount or 0,
        }


async def _main() -> None:
    parser = argparse.ArgumentParser(description="Reset password for an existing AURORA user.")
    parser.add_argument("--email", required=True, help="Existing user email address")
    args = parser.parse_args()

    pw1 = getpass.getpass(f"Enter new password for {args.email.strip().lower()} (min 8 chars): ")
    pw2 = getpass.getpass("Confirm new password: ")
    if pw1 != pw2:
        raise SystemExit("Error: Passwords do not match. No changes made.")

    result = await reset_existing_user_password(args.email, pw1)
    print(
        f"Password updated for {result['email']} (user_id={result['user_id']}, "
        f"active={result['is_active']}, verified={result['email_verified']}, "
        f"revoked_sessions={result['revoked_sessions']})."
    )


if __name__ == "__main__":
    asyncio.run(_main())
