"""
AURORA Authentication Gateway Endpoints:
- Capabilities discovery
- Email registration & cryptographic verification
- Password recovery & session-revoking reset
- Google OAuth 2.0 / OIDC (PKCE + state + nonce + ID token verification)
- Sign in with Apple (ES256 client secret + state + nonce + JWKS ID token verification)
- Controlled workspace onboarding & invitations
"""
import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional
from urllib.parse import urlparse

import jwt
from fastapi import APIRouter, Depends, Form, HTTPException, Request, Response, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database.session import get_db
from app.models.auth import (
    ExternalIdentity,
    OAuthStateRecord,
    User,
    UserSession,
    Workspace,
    WorkspaceInvitation,
    WorkspaceMembership,
)
from app.security.audit_service import record_security_event
from app.security.auth_service import (
    build_server_access_context,
    create_access_token,
    get_current_access_context,
)
from app.security.email_service import (
    consume_action_token,
    hash_action_token,
    is_smtp_configured,
    issue_action_token,
    send_auth_email,
)
from app.security.oauth_service import (
    build_apple_authorize_url,
    build_google_authorize_url,
    exchange_apple_code,
    exchange_google_code,
    generate_pkce_pair,
    is_apple_configured,
    is_google_configured,
    verify_apple_id_token,
    verify_google_id_token,
)
from app.security.passwords import hash_password
from app.security.rate_limiter import rate_limiter
from app.security.rbac import ServerAccessContext

router = APIRouter()


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def create_onboarding_token(user_id: str, ttl_minutes: int = 30) -> str:
    s = get_settings()
    now = _utc_now()
    payload = {
        "sub": user_id,
        "typ": "onboarding",
        "iss": s.AUTH_ISSUER,
        "aud": s.AUTH_AUDIENCE,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=ttl_minutes)).timestamp()),
    }
    return jwt.encode(payload, s.AUTH_SECRET_KEY, algorithm=s.AUTH_ALGORITHM)


def decode_onboarding_token(token: str) -> str:
    s = get_settings()
    try:
        claims = jwt.decode(
            token,
            s.AUTH_SECRET_KEY,
            algorithms=[s.AUTH_ALGORITHM],
            issuer=s.AUTH_ISSUER,
            audience=s.AUTH_AUDIENCE,
            options={"require": ["exp", "iat", "iss", "aud", "sub", "typ"]},
        )
        if claims.get("typ") != "onboarding":
            raise HTTPException(status_code=401, detail="Invalid onboarding session.")
        return str(claims["sub"])
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid or expired onboarding session.")


def set_onboarding_cookie(response: Response, token: str) -> None:
    s = get_settings()
    response.set_cookie(
        key="aurora_onboarding_token",
        value=token,
        httponly=True,
        samesite="lax",
        secure=(s.ENVIRONMENT == "production"),
        max_age=1800,
        path="/",
    )


def _set_workspace_cookie(response: Response, token: str, ttl_minutes: int) -> None:
    s = get_settings()
    response.set_cookie(
        key="aurora_access_token",
        value=token,
        httponly=True,
        samesite="lax",
        secure=(s.ENVIRONMENT == "production"),
        max_age=ttl_minutes * 60,
        path="/",
    )
    response.delete_cookie("aurora_onboarding_token", path="/")


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=8, max_length=255)


class VerifyEmailRequest(BaseModel):
    token: str = Field(..., min_length=10, max_length=255)


class EmailOnlyRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=10, max_length=255)
    new_password: str = Field(..., min_length=8, max_length=255)


class CreateWorkspaceRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    slug: Optional[str] = Field(default=None, min_length=2, max_length=100)


class CreateInvitationRequest(BaseModel):
    invited_email: str = Field(..., min_length=5, max_length=255)
    role: str = Field(default="analyst")


class AcceptInviteRequest(BaseModel):
    token: str = Field(..., min_length=10, max_length=255)


@router.get("/capabilities", summary="Get Authentication Provider & Policy Capabilities")
async def get_auth_capabilities() -> Dict[str, Any]:
    s = get_settings()
    return {
        "google_enabled": is_google_configured(),
        "apple_enabled": is_apple_configured(),
        "public_registration_enabled": bool(s.AUTH_ALLOW_PUBLIC_REGISTRATION),
        "self_service_workspace_enabled": bool(s.AUTH_ALLOW_SELF_SERVICE_WORKSPACE),
        "smtp_configured": is_smtp_configured(),
    }


@router.post("/register", summary="Register New Email Account")
async def register_account(
    req: RegisterRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    s = get_settings()
    if not s.AUTH_ALLOW_PUBLIC_REGISTRATION:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public email registration is disabled by administrator policy.",
        )

    client_ip = request.client.host if request.client else "unknown"
    norm_email = req.email.strip().lower()
    rate_limiter.check_and_consume(f"register:{client_ip}:{norm_email}", limit=s.RATE_LIMIT_REGISTER_PER_MIN)

    existing = (await db.execute(select(User).where(User.email == norm_email))).scalar_one_or_none()
    if existing:
        await record_security_event(
            db,
            action="auth:register_duplicate",
            resource_type="user",
            verdict="deny",
            denial_reason="duplicate_email",
        )
        await db.commit()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")

    try:
        pw_hash = hash_password(req.password)
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))

    user = User(
        email=norm_email,
        full_name=req.full_name.strip(),
        password_hash=pw_hash,
        is_active=True,
        is_system_admin=False,
        email_verified=False,
    )
    db.add(user)
    await db.flush()

    raw_tok = await issue_action_token(db, user_id=user.id, purpose="email_verify", ttl_minutes=60)
    verify_url = f"{s.AUTH_FRONTEND_BASE_URL.rstrip('/')}/?auth_view=verify-email&token={raw_tok}"
    delivery = send_auth_email(
        to_email=norm_email,
        subject="Verify your AURORA email address",
        text_body=(
            f"Hello {user.full_name},\n\n"
            f"Please verify your AURORA account by opening the link below (valid for 60 minutes):\n"
            f"{verify_url}\n\n"
            "If you did not create an AURORA account, you can ignore this message."
        ),
    )

    await record_security_event(
        db,
        principal_id=user.id,
        action="auth:register",
        resource_type="user",
        resource_id=user.id,
        verdict="allow",
        metadata={"email_delivered": delivery["delivered"], "delivery_reason": delivery["reason"]},
    )
    await db.commit()

    return {
        "status": "verification_required",
        "email": norm_email,
        "email_delivered": delivery["delivered"],
        "delivery_reason": delivery["reason"],
        "message": (
            "Account created. Please check your email to verify your address."
            if delivery["delivered"]
            else "Account created, but transactional email delivery is not configured on this server."
        ),
    }


@router.post("/verify-email", summary="Verify Email Address with Single-Use Token")
async def verify_email(
    req: VerifyEmailRequest,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    tok_rec = await consume_action_token(db, raw_token=req.token.strip(), purpose="email_verify")
    if not tok_rec:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verification link is invalid, expired, or already used.",
        )

    user = (await db.execute(select(User).where(User.id == tok_rec.user_id))).scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Account not found or inactive.")

    user.email_verified = True
    user.email_verified_at = _utc_now()
    await record_security_event(
        db,
        principal_id=user.id,
        action="auth:verify_email",
        resource_type="user",
        resource_id=user.id,
        verdict="allow",
    )
    await db.commit()
    return {"status": "verified", "message": "Email verified successfully. You can now sign in."}


@router.post("/resend-verification", summary="Resend Email Verification Link")
async def resend_verification(
    req: EmailOnlyRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    s = get_settings()
    client_ip = request.client.host if request.client else "unknown"
    norm_email = req.email.strip().lower()
    rate_limiter.check_and_consume(f"resend:{client_ip}:{norm_email}", limit=s.RATE_LIMIT_RECOVERY_PER_MIN)

    user = (await db.execute(select(User).where(User.email == norm_email))).scalar_one_or_none()
    delivery = {"delivered": False, "reason": "generic_response"}
    if user and user.is_active and not user.email_verified:
        raw_tok = await issue_action_token(db, user_id=user.id, purpose="email_verify", ttl_minutes=60)
        verify_url = f"{s.AUTH_FRONTEND_BASE_URL.rstrip('/')}/?auth_view=verify-email&token={raw_tok}"
        delivery = send_auth_email(
            to_email=norm_email,
            subject="Verify your AURORA email address",
            text_body=f"Verify your AURORA account (valid 60 minutes):\n{verify_url}\n",
        )
        await db.commit()

    return {
        "status": "ok",
        "email_delivered": delivery["delivered"],
        "message": "If an unverified account exists for that email, a verification link has been sent.",
    }


@router.post("/forgot-password", summary="Request Password Reset")
async def forgot_password(
    req: EmailOnlyRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    s = get_settings()
    client_ip = request.client.host if request.client else "unknown"
    norm_email = req.email.strip().lower()
    rate_limiter.check_and_consume(f"forgot:{client_ip}:{norm_email}", limit=s.RATE_LIMIT_RECOVERY_PER_MIN)

    user = (await db.execute(select(User).where(User.email == norm_email))).scalar_one_or_none()
    delivery = {"delivered": False, "reason": "generic_response"}
    if user and user.is_active:
        raw_tok = await issue_action_token(db, user_id=user.id, purpose="password_reset", ttl_minutes=15)
        reset_url = f"{s.AUTH_FRONTEND_BASE_URL.rstrip('/')}/?auth_view=reset-password&token={raw_tok}"
        delivery = send_auth_email(
            to_email=norm_email,
            subject="Reset your AURORA password",
            text_body=(
                f"Hello {user.full_name},\n\n"
                f"Use this single-use link to reset your AURORA password (valid for 15 minutes):\n"
                f"{reset_url}\n\n"
                "If you did not request a password reset, you can safely ignore this email."
            ),
        )
        await record_security_event(
            db,
            principal_id=user.id,
            action="auth:password_reset_requested",
            resource_type="user",
            resource_id=user.id,
            verdict="allow",
            metadata={"email_delivered": delivery["delivered"], "delivery_reason": delivery["reason"]},
        )
        await db.commit()

    return {
        "status": "ok",
        "email_delivered": delivery["delivered"],
        "message": "If an account exists for that email address, password reset instructions have been sent.",
    }


@router.post("/reset-password", summary="Reset Password and Revoke Active Sessions")
async def reset_password(
    req: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    try:
        pw_hash = hash_password(req.new_password)
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))

    tok_rec = await consume_action_token(db, raw_token=req.token.strip(), purpose="password_reset")
    if not tok_rec:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password reset link is invalid, expired, or already used.",
        )

    user = (await db.execute(select(User).where(User.id == tok_rec.user_id))).scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Account not found or inactive.")

    now = _utc_now()
    user.password_hash = pw_hash
    user.updated_at = now
    if not user.email_verified:
        user.email_verified = True
        user.email_verified_at = now

    # Revoke all active sessions on password reset
    await db.execute(
        update(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now, revoked_reason="password_reset")
    )
    await record_security_event(
        db,
        principal_id=user.id,
        action="auth:password_reset_completed",
        resource_type="user",
        resource_id=user.id,
        verdict="allow",
    )
    await db.commit()
    return {"status": "password_reset", "message": "Password updated and all active sessions revoked."}


OAUTH_BINDING_COOKIE = "aurora_oauth_binding"


def _clear_binding_cookie_header(cookie_path: str) -> Dict[str, str]:
    return {"Set-Cookie": f"{OAUTH_BINDING_COOKIE}=; Path={cookie_path}; Max-Age=0; HttpOnly; SameSite=Lax"}


def _safe_frontend_redirect_url(raw_url: str) -> str:
    parsed = urlparse((raw_url or "").strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise HTTPException(status_code=500, detail="Invalid AUTH_FRONTEND_BASE_URL configuration.")
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path or ''}"


async def _consume_oauth_state(
    db: AsyncSession,
    state_val: str,
    provider: str,
    binding_cookie: Optional[str],
    cookie_path: str,
) -> OAuthStateRecord:
    now = _utc_now()
    if not binding_cookie:
        raise HTTPException(
            status_code=400,
            detail="Missing OAuth browser-session binding cookie.",
            headers=_clear_binding_cookie_header(cookie_path),
        )

    stmt = (
        update(OAuthStateRecord)
        .where(
            OAuthStateRecord.state == state_val,
            OAuthStateRecord.provider == provider,
            OAuthStateRecord.consumed_at.is_(None),
            OAuthStateRecord.expires_at > now,
        )
        .values(consumed_at=now)
        .returning(OAuthStateRecord)
    )
    rec = (await db.execute(stmt)).scalar_one_or_none()
    if not rec:
        await db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Invalid, expired, or replayed OAuth state.",
            headers=_clear_binding_cookie_header(cookie_path),
        )

    expected_hash = rec.browser_binding_hash or ""
    actual_hash = hash_action_token(binding_cookie)
    if not expected_hash or not hmac.compare_digest(actual_hash, expected_hash):
        await db.commit()  # Keep state consumed so mismatched attempt cannot probe or replay it
        raise HTTPException(
            status_code=400,
            detail="OAuth browser-session binding mismatch.",
            headers=_clear_binding_cookie_header(cookie_path),
        )
    return rec


async def _finalize_oauth_user_login(
    db: AsyncSession,
    *,
    provider: str,
    issuer: str,
    subject: str,
    email: Optional[str],
    email_verified: bool,
    display_name: str,
) -> tuple[User, bool]:
    """
    Maps verified OIDC identity to a User.
    Never automatically links to an existing password account by email alone.
    Returns (user, is_new_user).
    """
    ext = (
        await db.execute(
            select(ExternalIdentity).where(
                ExternalIdentity.provider == provider,
                ExternalIdentity.subject == subject,
            )
        )
    ).scalar_one_or_none()

    if ext:
        user = (await db.execute(select(User).where(User.id == ext.user_id))).scalar_one_or_none()
        if not user or not user.is_active:
            raise HTTPException(status_code=403, detail="User account is inactive.")
        ext.last_login_at = _utc_now()
        return user, False

    norm_email = (email or "").strip().lower()
    if norm_email:
        existing_user = (await db.execute(select(User).where(User.email == norm_email))).scalar_one_or_none()
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "An existing AURORA account uses this email address. "
                    "Automatic OAuth linking is disabled for security; sign in with your password."
                ),
            )

    if not get_settings().AUTH_ALLOW_PUBLIC_REGISTRATION:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="New account registration via OAuth is disabled by administrator policy.",
        )

    fallback_email = norm_email or f"{provider}_{subject[:16]}@oauth.aurora.local"
    user = User(
        email=fallback_email,
        full_name=(display_name or fallback_email.split("@")[0]).strip()[:255],
        password_hash="!oauth-only-no-password",
        is_active=True,
        is_system_admin=False,
        email_verified=bool(email_verified),
        email_verified_at=_utc_now() if email_verified else None,
    )
    db.add(user)
    await db.flush()
    db.add(
        ExternalIdentity(
            user_id=user.id,
            provider=provider,
            issuer=issuer,
            subject=subject,
            provider_email=norm_email or None,
            email_verified_by_provider=bool(email_verified),
        )
    )
    return user, True


async def _issue_login_or_onboarding(
    db: AsyncSession,
    response: Response,
    user: User,
) -> Dict[str, Any]:
    s = get_settings()
    mems = (
        await db.execute(
            select(WorkspaceMembership, Workspace)
            .join(Workspace, Workspace.id == WorkspaceMembership.workspace_id)
            .where(WorkspaceMembership.user_id == user.id, Workspace.is_active.is_(True))
        )
    ).all()

    if not mems:
        ob_tok = create_onboarding_token(user.id)
        set_onboarding_cookie(response, ob_tok)
        return {"onboarding_required": True, "user_id": user.id}

    _, workspace = mems[0]
    session_id = f"sess_{uuid.uuid4().hex[:16]}"
    token, expires_at = create_access_token(user_id=user.id, workspace_id=workspace.id, session_id=session_id)
    db.add(UserSession(id=session_id, user_id=user.id, workspace_id=workspace.id, expires_at=expires_at))
    await build_server_access_context(db, user_id=user.id, workspace_id=workspace.id, session_id=session_id)
    _set_workspace_cookie(response, token, s.AUTH_ACCESS_TOKEN_TTL_MINUTES)
    return {"onboarding_required": False, "user_id": user.id}


@router.get("/oauth/google/start", summary="Start Google OAuth 2.0 / OIDC Login")
async def google_oauth_start(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> RedirectResponse:
    if not is_google_configured():
        raise HTTPException(status_code=503, detail="Google OAuth is not configured on this server.")
    s = get_settings()
    client_ip = request.client.host if request.client else "unknown"
    rate_limiter.check_and_consume(f"oauth_start:{client_ip}:google", limit=s.RATE_LIMIT_OAUTH_PER_MIN)

    state = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(32)
    binding_secret = secrets.token_urlsafe(32)
    verifier, challenge = generate_pkce_pair()
    db.add(
        OAuthStateRecord(
            state=state,
            provider="google",
            nonce=nonce,
            code_verifier=verifier,
            browser_binding_hash=hash_action_token(binding_secret),
            expires_at=_utc_now() + timedelta(minutes=10),
        )
    )
    await db.commit()
    redir = RedirectResponse(build_google_authorize_url(state=state, nonce=nonce, code_challenge=challenge), status_code=302)
    redir.set_cookie(
        key=OAUTH_BINDING_COOKIE,
        value=binding_secret,
        httponly=True,
        samesite="lax",
        secure=(s.ENVIRONMENT == "production" or request.url.scheme == "https"),
        max_age=600,
        path="/api/v1/auth/oauth/google",
    )
    return redir


@router.get("/oauth/google/callback", summary="Handle Google OAuth 2.0 / OIDC Callback")
async def google_oauth_callback(
    code: str,
    state: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> RedirectResponse:
    s = get_settings()
    cookie_path = "/api/v1/auth/oauth/google"
    st_rec = await _consume_oauth_state(
        db,
        state,
        "google",
        request.cookies.get(OAUTH_BINDING_COOKIE),
        cookie_path,
    )
    tok_data = await exchange_google_code(code=code, code_verifier=st_rec.code_verifier or "")
    raw_id_tok = tok_data.get("id_token")
    if not raw_id_tok:
        await db.commit()
        raise HTTPException(status_code=400, detail="Missing Google ID token.", headers=_clear_binding_cookie_header(cookie_path))
    try:
        claims = verify_google_id_token(raw_id_tok, expected_nonce=st_rec.nonce)
    except Exception as exc:
        await db.commit()
        raise HTTPException(status_code=401, detail=f"Google ID token verification failed: {exc}", headers=_clear_binding_cookie_header(cookie_path))

    try:
        user, _ = await _finalize_oauth_user_login(
            db,
            provider="google",
            issuer=claims["issuer"],
            subject=claims["subject"],
            email=claims["email"],
            email_verified=claims["email_verified"],
            display_name=claims.get("name", ""),
        )
    except HTTPException as exc:
        await db.commit()
        raise HTTPException(status_code=exc.status_code, detail=exc.detail, headers=_clear_binding_cookie_header(cookie_path))

    redir = RedirectResponse(url=_safe_frontend_redirect_url(s.AUTH_FRONTEND_BASE_URL), status_code=302)
    redir.delete_cookie(OAUTH_BINDING_COOKIE, path=cookie_path)
    await _issue_login_or_onboarding(db, redir, user)
    await record_security_event(
        db,
        principal_id=user.id,
        action="auth:oauth_google_login",
        resource_type="session",
        verdict="allow",
    )
    await db.commit()
    return redir


@router.get("/oauth/apple/start", summary="Start Sign in with Apple")
async def apple_oauth_start(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> RedirectResponse:
    if not is_apple_configured():
        raise HTTPException(status_code=503, detail="Sign in with Apple is not configured on this server.")
    s = get_settings()
    client_ip = request.client.host if request.client else "unknown"
    rate_limiter.check_and_consume(f"oauth_start:{client_ip}:apple", limit=s.RATE_LIMIT_OAUTH_PER_MIN)

    state = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(32)
    binding_secret = secrets.token_urlsafe(32)
    db.add(
        OAuthStateRecord(
            state=state,
            provider="apple",
            nonce=nonce,
            browser_binding_hash=hash_action_token(binding_secret),
            expires_at=_utc_now() + timedelta(minutes=10),
        )
    )
    await db.commit()
    is_https = s.ENVIRONMENT == "production" or request.url.scheme == "https" or s.APPLE_REDIRECT_URI.startswith("https://")
    redir = RedirectResponse(build_apple_authorize_url(state=state, nonce=nonce), status_code=302)
    # Apple uses cross-origin form_post; SameSite=None + Secure is required in HTTPS deployments
    redir.set_cookie(
        key=OAUTH_BINDING_COOKIE,
        value=binding_secret,
        httponly=True,
        samesite="none" if is_https else "lax",
        secure=is_https,
        max_age=600,
        path="/api/v1/auth/oauth/apple",
    )
    return redir


@router.post("/oauth/apple/callback", summary="Handle Sign in with Apple Form Post Callback")
async def apple_oauth_callback(
    request: Request,
    code: str = Form(...),
    state: str = Form(...),
    id_token: Optional[str] = Form(default=None),
    db: AsyncSession = Depends(get_db),
) -> RedirectResponse:
    s = get_settings()
    cookie_path = "/api/v1/auth/oauth/apple"
    st_rec = await _consume_oauth_state(
        db,
        state,
        "apple",
        request.cookies.get(OAUTH_BINDING_COOKIE),
        cookie_path,
    )
    tok_data = await exchange_apple_code(code=code)
    raw_id_tok = tok_data.get("id_token") or id_token
    if not raw_id_tok:
        await db.commit()
        raise HTTPException(status_code=400, detail="Missing Apple ID token.", headers=_clear_binding_cookie_header(cookie_path))
    try:
        claims = verify_apple_id_token(raw_id_tok, expected_nonce=st_rec.nonce)
    except Exception as exc:
        await db.commit()
        raise HTTPException(status_code=401, detail=f"Apple ID token verification failed: {exc}", headers=_clear_binding_cookie_header(cookie_path))

    try:
        user, _ = await _finalize_oauth_user_login(
            db,
            provider="apple",
            issuer=claims["issuer"],
            subject=claims["subject"],
            email=claims["email"],
            email_verified=claims["email_verified"],
            display_name="",
        )
    except HTTPException as exc:
        await db.commit()
        raise HTTPException(status_code=exc.status_code, detail=exc.detail, headers=_clear_binding_cookie_header(cookie_path))

    redir = RedirectResponse(url=_safe_frontend_redirect_url(s.AUTH_FRONTEND_BASE_URL), status_code=303)
    redir.delete_cookie(OAUTH_BINDING_COOKIE, path=cookie_path)
    await _issue_login_or_onboarding(db, redir, user)
    await record_security_event(
        db,
        principal_id=user.id,
        action="auth:oauth_apple_login",
        resource_type="session",
        verdict="allow",
    )
    await db.commit()
    return redir


async def _resolve_onboarding_user(request: Request, db: AsyncSession) -> User:
    ob_cookie = request.cookies.get("aurora_onboarding_token")
    if not ob_cookie:
        raise HTTPException(status_code=401, detail="Onboarding session required.")
    user_id = decode_onboarding_token(ob_cookie)
    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="Account not found or inactive.")
    return user


@router.get("/onboarding/status", summary="Check Onboarding Session Status")
async def get_onboarding_status(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    user = await _resolve_onboarding_user(request, db)
    s = get_settings()
    return {
        "onboarding_required": True,
        "user": {"user_id": user.id, "email": user.email, "full_name": user.full_name},
        "allow_self_service_workspace": bool(s.AUTH_ALLOW_SELF_SERVICE_WORKSPACE),
    }


@router.post("/onboarding/create-workspace", summary="Create Personal Workspace During Onboarding")
async def onboarding_create_workspace(
    req: CreateWorkspaceRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    s = get_settings()
    if not s.AUTH_ALLOW_SELF_SERVICE_WORKSPACE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Self-service workspace creation is disabled by administrator policy. Use an invitation.",
        )
    user = await _resolve_onboarding_user(request, db)
    raw_slug = (req.slug or req.name).strip().lower().replace(" ", "-")
    slug = "".join(ch for ch in raw_slug if ch.isalnum() or ch == "-")[:80] or f"ws-{uuid.uuid4().hex[:6]}"
    existing_ws = (await db.execute(select(Workspace).where(Workspace.slug == slug))).scalar_one_or_none()
    if existing_ws:
        slug = f"{slug[:70]}-{uuid.uuid4().hex[:6]}"

    ws = Workspace(slug=slug, name=req.name.strip(), is_active=True)
    db.add(ws)
    await db.flush()
    db.add(WorkspaceMembership(user_id=user.id, workspace_id=ws.id, role="admin"))

    session_id = f"sess_{uuid.uuid4().hex[:16]}"
    token, expires_at = create_access_token(user_id=user.id, workspace_id=ws.id, session_id=session_id)
    db.add(UserSession(id=session_id, user_id=user.id, workspace_id=ws.id, expires_at=expires_at))
    await db.flush()
    ctx = await build_server_access_context(db, user_id=user.id, workspace_id=ws.id, session_id=session_id)
    await record_security_event(
        db,
        principal_id=user.id,
        workspace_id=ws.id,
        action="auth:onboarding_create_workspace",
        resource_type="workspace",
        resource_id=ws.id,
        verdict="allow",
    )
    await db.commit()
    _set_workspace_cookie(response, token, s.AUTH_ACCESS_TOKEN_TTL_MINUTES)
    return {"access_token": token, "context": ctx.model_dump()}


@router.post("/invitations", summary="Create Workspace Invitation (Admin Only)")
async def create_workspace_invitation(
    req: CreateInvitationRequest,
    ctx: ServerAccessContext = Depends(get_current_access_context),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    if ctx.role != "admin":
        raise HTTPException(status_code=403, detail="Only workspace administrators can issue invitations.")
    rate_limiter.check_and_consume(
        f"invite:{ctx.workspace_id}:{ctx.user_id}",
        limit=get_settings().RATE_LIMIT_INVITATIONS_PER_MIN,
    )
    if req.role not in ("admin", "analyst", "viewer"):
        raise HTTPException(status_code=400, detail="Invalid role. Must be admin, analyst, or viewer.")

    raw_token = secrets.token_urlsafe(24)
    inv = WorkspaceInvitation(
        workspace_id=ctx.workspace_id,
        invited_email=req.invited_email.strip().lower(),
        role=req.role,
        token_hash=hash_action_token(raw_token),
        invited_by_user_id=ctx.user_id,
        expires_at=_utc_now() + timedelta(days=7),
    )
    db.add(inv)
    await record_security_event(
        db,
        principal_id=ctx.user_id,
        workspace_id=ctx.workspace_id,
        action="auth:create_invitation",
        resource_type="workspace_invitation",
        resource_id=inv.id,
        verdict="allow",
    )
    await db.commit()
    return {
        "invitation_id": inv.id,
        "workspace_id": ctx.workspace_id,
        "invited_email": inv.invited_email,
        "role": inv.role,
        "invitation_token": raw_token,
        "expires_at": inv.expires_at.isoformat(),
    }


@router.post("/onboarding/accept-invite", summary="Accept Workspace Invitation")
async def accept_workspace_invitation(
    req: AcceptInviteRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    user = await _resolve_onboarding_user(request, db)
    th = hash_action_token(req.token.strip())
    now = _utc_now()
    inv = (
        await db.execute(
            update(WorkspaceInvitation)
            .where(
                WorkspaceInvitation.token_hash == th,
                WorkspaceInvitation.accepted_at.is_(None),
                WorkspaceInvitation.expires_at > now,
                WorkspaceInvitation.invited_email == user.email.strip().lower(),
            )
            .values(accepted_at=now)
            .returning(WorkspaceInvitation)
        )
    ).scalar_one_or_none()
    if not inv:
        existing_inv = (await db.execute(select(WorkspaceInvitation).where(WorkspaceInvitation.token_hash == th))).scalar_one_or_none()
        if existing_inv and existing_inv.invited_email != user.email.strip().lower():
            raise HTTPException(status_code=403, detail="This invitation was issued for a different email address.")
        raise HTTPException(status_code=400, detail="Invitation is invalid, expired, or already used.")

    existing_mem = (
        await db.execute(
            select(WorkspaceMembership).where(
                WorkspaceMembership.user_id == user.id,
                WorkspaceMembership.workspace_id == inv.workspace_id,
            )
        )
    ).scalar_one_or_none()
    if not existing_mem:
        db.add(WorkspaceMembership(user_id=user.id, workspace_id=inv.workspace_id, role=inv.role))

    session_id = f"sess_{uuid.uuid4().hex[:16]}"
    token, expires_at = create_access_token(user_id=user.id, workspace_id=inv.workspace_id, session_id=session_id)
    db.add(UserSession(id=session_id, user_id=user.id, workspace_id=inv.workspace_id, expires_at=expires_at))
    await db.flush()
    ctx = await build_server_access_context(db, user_id=user.id, workspace_id=inv.workspace_id, session_id=session_id)
    await record_security_event(
        db,
        principal_id=user.id,
        workspace_id=inv.workspace_id,
        action="auth:accept_invitation",
        resource_type="workspace_invitation",
        resource_id=inv.id,
        verdict="allow",
    )
    await db.commit()
    _set_workspace_cookie(response, token, get_settings().AUTH_ACCESS_TOKEN_TTL_MINUTES)
    return {"access_token": token, "context": ctx.model_dump()}


@router.post("/onboarding/logout", summary="Clear Onboarding Session")
async def onboarding_logout(response: Response) -> Dict[str, Any]:
    response.delete_cookie("aurora_onboarding_token", path="/")
    response.delete_cookie("aurora_access_token", path="/")
    return {"status": "logged_out"}
