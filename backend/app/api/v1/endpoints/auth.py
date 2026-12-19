import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database.session import get_db
from app.models.auth import UserSession, Workspace, WorkspaceMembership
from app.security.audit_service import record_security_event
from app.security.auth_service import (
    authenticate_user,
    build_server_access_context,
    create_access_token,
    get_current_access_context,
)
from app.security.rate_limiter import rate_limiter
from app.security.rbac import ServerAccessContext

router = APIRouter()


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=255)
    workspace_slug: Optional[str] = Field(default=None, max_length=100)


class SwitchWorkspaceRequest(BaseModel):
    workspace_id: str = Field(..., min_length=2, max_length=64)


def _set_auth_cookie(response: Response, token: str, ttl_minutes: int) -> None:
    settings = get_settings()
    response.set_cookie(
        key="aurora_access_token",
        value=token,
        httponly=True,
        samesite="lax",
        secure=(settings.ENVIRONMENT == "production"),
        max_age=ttl_minutes * 60,
        path="/",
    )


@router.post("/login", summary="Authenticate User and Start Workspace Session")
async def login(
    req: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    settings = get_settings()
    client_ip = request.client.host if request.client else "unknown"
    rate_limiter.check_and_consume(
        f"login:{client_ip}:{req.email.strip().lower()}",
        limit=settings.RATE_LIMIT_LOGIN_PER_MIN,
    )

    user = await authenticate_user(db, req.email, req.password)
    if not user:
        await record_security_event(
            db,
            action="auth:login_failed",
            resource_type="session",
            verdict="deny",
            denial_reason="invalid_credentials",
            metadata={"email": req.email.strip().lower()},
        )
        await db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")

    if not getattr(user, "email_verified", True):
        await record_security_event(
            db,
            principal_id=user.id,
            workspace_id=None,
            action="auth:login",
            resource_type="session",
            verdict="deny",
            denial_reason="email_not_verified",
        )
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email verification is required before signing in.",
        )

    mem_query = (
        select(WorkspaceMembership, Workspace)
        .join(Workspace, Workspace.id == WorkspaceMembership.workspace_id)
        .where(WorkspaceMembership.user_id == user.id, Workspace.is_active.is_(True))
    )
    if req.workspace_slug:
        mem_query = mem_query.where(Workspace.slug == req.workspace_slug)

    mem_res = await db.execute(mem_query)
    row = mem_res.first()
    if not row:
        if not req.workspace_slug:
            from app.api.v1.endpoints.auth_gateway import create_onboarding_token, set_onboarding_cookie

            ob_tok = create_onboarding_token(user.id)
            set_onboarding_cookie(response, ob_tok)
            await record_security_event(
                db,
                principal_id=user.id,
                workspace_id=None,
                action="auth:login_onboarding",
                resource_type="session",
                verdict="allow",
            )
            await db.commit()
            return {
                "onboarding_required": True,
                "user": {
                    "user_id": user.id,
                    "email": user.email,
                    "full_name": user.full_name,
                },
            }
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No active workspace membership found.")

    _, workspace = row
    session_id = f"sess_{uuid.uuid4().hex[:16]}"
    token, expires_at = create_access_token(
        user_id=user.id,
        workspace_id=workspace.id,
        session_id=session_id,
    )
    db.add(
        UserSession(
            id=session_id,
            user_id=user.id,
            workspace_id=workspace.id,
            expires_at=expires_at,
        )
    )
    ctx = await build_server_access_context(db, user_id=user.id, workspace_id=workspace.id, session_id=session_id)
    await record_security_event(
        db,
        principal_id=user.id,
        workspace_id=workspace.id,
        action="auth:login_success",
        resource_type="session",
        resource_id=session_id,
        verdict="allow",
    )
    await db.commit()

    _set_auth_cookie(response, token, settings.AUTH_ACCESS_TOKEN_TTL_MINUTES)
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_at": expires_at.isoformat(),
        "context": ctx.model_dump(),
    }


@router.post("/logout", summary="Logout and Revoke Current Session")
async def logout(
    response: Response,
    ctx: ServerAccessContext = Depends(get_current_access_context),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    res = await db.execute(select(UserSession).where(UserSession.id == ctx.session_id))
    sess = res.scalar_one_or_none()
    if sess and sess.revoked_at is None:
        sess.revoked_at = datetime.now(timezone.utc)
        sess.revoked_reason = "user_logout"

    await record_security_event(
        db,
        principal_id=ctx.user_id,
        workspace_id=ctx.workspace_id,
        action="auth:logout",
        resource_type="session",
        resource_id=ctx.session_id,
        verdict="allow",
    )
    await db.commit()
    response.delete_cookie("aurora_access_token", path="/")
    response.delete_cookie("aurora_onboarding_token", path="/")
    return {"logged_out": True, "session_id": ctx.session_id}


@router.get("/me", summary="Get Current Authenticated User & Workspace Context")
async def get_me(
    ctx: ServerAccessContext = Depends(get_current_access_context),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    res = await db.execute(
        select(WorkspaceMembership, Workspace)
        .join(Workspace, Workspace.id == WorkspaceMembership.workspace_id)
        .where(WorkspaceMembership.user_id == ctx.user_id, Workspace.is_active.is_(True))
    )
    workspaces: List[Dict[str, Any]] = [
        {"workspace_id": w.id, "slug": w.slug, "name": w.name, "role": m.role}
        for m, w in res.all()
    ]
    return {"context": ctx.model_dump(), "workspaces": workspaces}


@router.post("/switch-workspace", summary="Switch Active Workspace for Current Session")
async def switch_workspace(
    req: SwitchWorkspaceRequest,
    response: Response,
    ctx: ServerAccessContext = Depends(get_current_access_context),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    new_ctx = await build_server_access_context(
        db,
        user_id=ctx.user_id,
        workspace_id=req.workspace_id,
        session_id=ctx.session_id,
    )
    sess_res = await db.execute(select(UserSession).where(UserSession.id == ctx.session_id))
    sess = sess_res.scalar_one_or_none()
    if sess:
        sess.workspace_id = new_ctx.workspace_id

    token, expires_at = create_access_token(
        user_id=new_ctx.user_id,
        workspace_id=new_ctx.workspace_id,
        session_id=ctx.session_id,
    )
    await record_security_event(
        db,
        principal_id=new_ctx.user_id,
        workspace_id=new_ctx.workspace_id,
        action="auth:switch_workspace",
        resource_type="workspace",
        resource_id=new_ctx.workspace_id,
        verdict="allow",
    )
    await db.commit()
    _set_auth_cookie(response, token, get_settings().AUTH_ACCESS_TOKEN_TTL_MINUTES)
    return {"access_token": token, "expires_at": expires_at.isoformat(), "context": new_ctx.model_dump()}
