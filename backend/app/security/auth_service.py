import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Callable, Optional
import jwt
from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database.session import get_db
from app.models.auth import DatasetPermission, User, UserSession, Workspace, WorkspaceMembership
from app.security.audit_service import record_security_event
from app.security.passwords import verify_password
from app.security.rbac import DatasetGrant, Permission, ServerAccessContext, resolve_role_permissions


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def create_access_token(
    *,
    user_id: str,
    workspace_id: str,
    session_id: str,
    ttl_minutes: Optional[int] = None,
) -> tuple[str, datetime]:
    settings = get_settings()
    now = _utc_now()
    exp = now + timedelta(minutes=ttl_minutes or settings.AUTH_ACCESS_TOKEN_TTL_MINUTES)
    payload = {
        "sub": user_id,
        "ws": workspace_id,
        "jti": session_id,
        "iss": settings.AUTH_ISSUER,
        "aud": settings.AUTH_AUDIENCE,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, settings.AUTH_SECRET_KEY, algorithm=settings.AUTH_ALGORITHM)
    return token, exp


def decode_access_token(token: str) -> dict:
    settings = get_settings()
    try:
        return jwt.decode(
            token,
            settings.AUTH_SECRET_KEY,
            algorithms=[settings.AUTH_ALGORITHM],
            issuer=settings.AUTH_ISSUER,
            audience=settings.AUTH_AUDIENCE,
            options={"require": ["exp", "iat", "iss", "aud", "sub", "jti", "ws"]},
        )
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication session expired.")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication credentials.")


async def authenticate_user(db: AsyncSession, email: str, password: str) -> Optional[User]:
    res = await db.execute(select(User).where(User.email == email.strip().lower()))
    user = res.scalar_one_or_none()
    if not user or not user.is_active:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user


async def build_server_access_context(
    db: AsyncSession,
    *,
    user_id: str,
    workspace_id: str,
    session_id: str,
) -> ServerAccessContext:
    user_res = await db.execute(select(User).where(User.id == user_id))
    user = user_res.scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account is inactive or missing.")

    ws_res = await db.execute(select(Workspace).where(Workspace.id == workspace_id))
    ws = ws_res.scalar_one_or_none()
    if not ws or not ws.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Workspace is inactive or unavailable.")

    mem_res = await db.execute(
        select(WorkspaceMembership).where(
            WorkspaceMembership.user_id == user_id,
            WorkspaceMembership.workspace_id == workspace_id,
        )
    )
    mem = mem_res.scalar_one_or_none()
    if not mem:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied for requested workspace.")

    dp_res = await db.execute(
        select(DatasetPermission).where(DatasetPermission.workspace_id == workspace_id)
    )
    grants: dict[str, DatasetGrant] = {}
    for dp in dp_res.scalars().all():
        grants[dp.dataset_id] = DatasetGrant(
            dataset_id=dp.dataset_id,
            allowed_tables=json.loads(dp.allowed_tables_json or '["*"]'),
            allowed_metrics=json.loads(dp.allowed_metrics_json or '["*"]'),
            can_query=bool(dp.can_query),
            can_export=bool(dp.can_export),
        )

    settings = get_settings()
    return ServerAccessContext(
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        workspace_id=ws.id,
        workspace_slug=ws.slug,
        workspace_name=ws.name,
        role=mem.role,
        permissions=resolve_role_permissions(mem.role),
        authorized_datasets=sorted(grants.keys()),
        dataset_grants=grants,
        session_id=session_id,
        policy_version=settings.AUTH_POLICY_VERSION,
        is_system_admin=bool(user.is_system_admin),
        enforced_auth=True,
    )


async def resolve_token_to_context(db: AsyncSession, token: str, workspace_override: Optional[str] = None) -> ServerAccessContext:
    claims = decode_access_token(token)
    jti = claims["jti"]
    user_id = claims["sub"]
    token_ws_id = claims["ws"]

    sess_res = await db.execute(select(UserSession).where(UserSession.id == jti))
    sess = sess_res.scalar_one_or_none()
    if not sess or sess.revoked_at is not None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session has been revoked.")

    now = _utc_now()
    exp_at = sess.expires_at
    if exp_at.tzinfo is None:
        exp_at = exp_at.replace(tzinfo=timezone.utc)
    if exp_at <= now:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session has expired.")

    target_ws = workspace_override or sess.workspace_id or token_ws_id
    return await build_server_access_context(db, user_id=user_id, workspace_id=target_ws, session_id=jti)


def _extract_token(request: Request, authorization: Optional[str]) -> Optional[str]:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization.split(" ", 1)[1].strip()
    cookie_tok = request.cookies.get("aurora_access_token")
    if cookie_tok:
        return cookie_tok.strip()
    return None


async def get_current_access_context(
    request: Request,
    authorization: Optional[str] = Header(default=None),
    x_workspace_id: Optional[str] = Header(default=None),
    db: AsyncSession = Depends(get_db),
) -> ServerAccessContext:
    token = _extract_token(request, authorization)
    if not token:
        await record_security_event(
            db,
            action="auth:missing_credentials",
            resource_type="endpoint",
            resource_id=str(request.url.path),
            verdict="deny",
            denial_reason="missing_credentials",
        )
        await db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    ctx = await resolve_token_to_context(db, token, workspace_override=x_workspace_id)
    from app.database.session import set_rls_workspace_context
    await set_rls_workspace_context(db, ctx.workspace_id)
    return ctx


def require_permission(perm: Permission) -> Callable:
    async def _checker(
        request: Request,
        ctx: ServerAccessContext = Depends(get_current_access_context),
        db: AsyncSession = Depends(get_db),
    ) -> ServerAccessContext:
        if not ctx.has_permission(perm):
            await record_security_event(
                db,
                principal_id=ctx.user_id,
                workspace_id=ctx.workspace_id,
                action=f"rbac:check:{perm.value}",
                resource_type="endpoint",
                resource_id=str(request.url.path),
                verdict="deny",
                denial_reason="insufficient_role_permission",
            )
            await db.commit()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission '{perm.value}' required for role '{ctx.role}'.",
            )
        return ctx

    return _checker
