import json
from typing import Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db
from app.models.auth import DatasetPermission, SecurityAuditEvent, User, WorkspaceMembership
from app.security.audit_service import record_security_event
from app.security.auth_service import require_permission
from app.security.rbac import Permission, ServerAccessContext

router = APIRouter()


class UpdateMemberRoleRequest(BaseModel):
    email: str = Field(..., min_length=3)
    role: str = Field(..., pattern="^(admin|analyst|viewer)$")


class DatasetPermissionRequest(BaseModel):
    dataset_id: str = Field(..., min_length=2)
    allowed_tables: List[str] = Field(default_factory=lambda: ["*"])
    allowed_metrics: List[str] = Field(default_factory=lambda: ["*"])
    can_query: bool = True
    can_export: bool = True


@router.get("/members", summary="List Workspace Members")
async def list_members(
    ctx: ServerAccessContext = Depends(require_permission(Permission.WORKSPACE_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> List[Dict[str, Any]]:
    res = await db.execute(
        select(WorkspaceMembership, User)
        .join(User, User.id == WorkspaceMembership.user_id)
        .where(WorkspaceMembership.workspace_id == ctx.workspace_id)
    )
    return [
        {
            "user_id": u.id,
            "email": u.email,
            "full_name": u.full_name,
            "role": m.role,
            "is_active": u.is_active,
        }
        for m, u in res.all()
    ]


@router.post("/members", summary="Add or Update Workspace Member Role")
async def upsert_member(
    req: UpdateMemberRoleRequest,
    ctx: ServerAccessContext = Depends(require_permission(Permission.WORKSPACE_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    u_res = await db.execute(select(User).where(User.email == req.email.strip().lower()))
    user = u_res.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    m_res = await db.execute(
        select(WorkspaceMembership).where(
            WorkspaceMembership.user_id == user.id,
            WorkspaceMembership.workspace_id == ctx.workspace_id,
        )
    )
    mem = m_res.scalar_one_or_none()
    if not mem:
        mem = WorkspaceMembership(user_id=user.id, workspace_id=ctx.workspace_id, role=req.role)
        db.add(mem)
    else:
        mem.role = req.role

    await record_security_event(
        db,
        principal_id=ctx.user_id,
        workspace_id=ctx.workspace_id,
        action="governance:update_membership",
        resource_type="user",
        resource_id=user.id,
        verdict="allow",
        metadata={"new_role": req.role},
    )
    await db.commit()
    return {"user_id": user.id, "email": user.email, "workspace_id": ctx.workspace_id, "role": req.role}


@router.get("/dataset-permissions", summary="List Workspace Dataset Permissions")
async def list_dataset_permissions(
    ctx: ServerAccessContext = Depends(require_permission(Permission.DATASET_LIST)),
    db: AsyncSession = Depends(get_db),
) -> List[Dict[str, Any]]:
    res = await db.execute(
        select(DatasetPermission).where(DatasetPermission.workspace_id == ctx.workspace_id)
    )
    return [
        {
            "dataset_id": dp.dataset_id,
            "allowed_tables": json.loads(dp.allowed_tables_json or '["*"]'),
            "allowed_metrics": json.loads(dp.allowed_metrics_json or '["*"]'),
            "can_query": dp.can_query,
            "can_export": dp.can_export,
        }
        for dp in res.scalars().all()
    ]


@router.post("/dataset-permissions", summary="Grant or Update Dataset Access")
async def upsert_dataset_permission(
    req: DatasetPermissionRequest,
    ctx: ServerAccessContext = Depends(require_permission(Permission.WORKSPACE_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    res = await db.execute(
        select(DatasetPermission).where(
            DatasetPermission.workspace_id == ctx.workspace_id,
            DatasetPermission.dataset_id == req.dataset_id,
        )
    )
    dp = res.scalar_one_or_none()
    if not dp:
        dp = DatasetPermission(
            workspace_id=ctx.workspace_id,
            dataset_id=req.dataset_id,
            allowed_tables_json=json.dumps(req.allowed_tables),
            allowed_metrics_json=json.dumps(req.allowed_metrics),
            can_query=req.can_query,
            can_export=req.can_export,
        )
        db.add(dp)
    else:
        dp.allowed_tables_json = json.dumps(req.allowed_tables)
        dp.allowed_metrics_json = json.dumps(req.allowed_metrics)
        dp.can_query = req.can_query
        dp.can_export = req.can_export

    await record_security_event(
        db,
        principal_id=ctx.user_id,
        workspace_id=ctx.workspace_id,
        action="governance:update_dataset_permission",
        resource_type="dataset",
        resource_id=req.dataset_id,
        verdict="allow",
        metadata={"can_query": req.can_query, "can_export": req.can_export},
    )
    await db.commit()
    from app.services.query_cache import safe_query_cache
    safe_query_cache.invalidate_workspace(ctx.workspace_id)
    return {"workspace_id": ctx.workspace_id, "dataset_id": req.dataset_id, "can_query": req.can_query, "can_export": req.can_export}


@router.get("/audit-events", summary="Retrieve Workspace Security Audit Events")
async def list_audit_events(
    limit: int = 50,
    ctx: ServerAccessContext = Depends(require_permission(Permission.AUDIT_READ)),
    db: AsyncSession = Depends(get_db),
) -> List[Dict[str, Any]]:
    res = await db.execute(
        select(SecurityAuditEvent)
        .where(SecurityAuditEvent.workspace_id == ctx.workspace_id)
        .order_by(SecurityAuditEvent.timestamp.desc())
        .limit(min(max(limit, 1), 200))
    )
    events = res.scalars().all()
    return [
        {
            "event_id": e.event_id,
            "timestamp": e.timestamp.isoformat() if e.timestamp else None,
            "principal_id": e.principal_id,
            "workspace_id": e.workspace_id,
            "action": e.action,
            "resource_type": e.resource_type,
            "resource_id": e.resource_id,
            "verdict": e.verdict,
            "denial_reason": e.denial_reason,
            "run_id": e.run_id,
            "step_id": e.step_id,
            "duration_ms": e.duration_ms,
        }
        for e in events
    ]


@router.get("/mcp-status", summary="MCP Server & PostgreSQL Role Health")
async def get_mcp_status(
    ctx: ServerAccessContext = Depends(require_permission(Permission.DATASET_LIST)),
) -> Dict[str, Any]:
    return {
        "mcp_server": "aurora-v2-analytics",
        "mcp_version": "3.0.0",
        "transport": "stdio",
        "tools": ["list_datasets", "describe_schema", "validate_plan", "execute_query"],
        "workspace_id": ctx.workspace_id,
        "policy_version": ctx.policy_version,
    }
