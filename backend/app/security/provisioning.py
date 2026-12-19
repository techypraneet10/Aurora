"""
Administrative user & workspace provisioning utility for AURORA V2.
Usage:
    python -m app.security.provisioning --email admin@example.com --name "Workspace Admin" --workspace-slug default --role admin
Password is read interactively via getpass or AURORA_PROVISION_PASSWORD env var.
"""
import argparse
import asyncio
import getpass
import json
import os
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import AsyncSessionLocal
from app.models.auth import DatasetPermission, User, Workspace, WorkspaceMembership
from app.security.passwords import hash_password


async def provision_user_and_workspace(
    db: AsyncSession,
    *,
    email: str,
    full_name: str,
    password: str,
    workspace_slug: str,
    workspace_name: str,
    role: str = "admin",
    is_system_admin: bool = False,
    grant_olist_dataset: bool = True,
) -> dict:
    norm_email = email.strip().lower()
    res = await db.execute(select(User).where(User.email == norm_email))
    user = res.scalar_one_or_none()
    if not user:
        user = User(
            email=norm_email,
            full_name=full_name,
            password_hash=hash_password(password),
            is_active=True,
            is_system_admin=is_system_admin,
        )
        db.add(user)
        await db.flush()

    ws_res = await db.execute(select(Workspace).where(Workspace.slug == workspace_slug))
    ws = ws_res.scalar_one_or_none()
    if not ws:
        ws = Workspace(slug=workspace_slug, name=workspace_name, is_active=True)
        db.add(ws)
        await db.flush()

    mem_res = await db.execute(
        select(WorkspaceMembership).where(
            WorkspaceMembership.user_id == user.id,
            WorkspaceMembership.workspace_id == ws.id,
        )
    )
    mem = mem_res.scalar_one_or_none()
    if not mem:
        mem = WorkspaceMembership(user_id=user.id, workspace_id=ws.id, role=role)
        db.add(mem)
    else:
        mem.role = role

    if grant_olist_dataset:
        dp_res = await db.execute(
            select(DatasetPermission).where(
                DatasetPermission.workspace_id == ws.id,
                DatasetPermission.dataset_id == "olist_brazilian_ecommerce",
            )
        )
        if not dp_res.scalar_one_or_none():
            db.add(
                DatasetPermission(
                    workspace_id=ws.id,
                    dataset_id="olist_brazilian_ecommerce",
                    allowed_tables_json=json.dumps(["*"]),
                    allowed_metrics_json=json.dumps(["*"]),
                    can_query=True,
                    can_export=True,
                )
            )

    await db.commit()
    return {"user_id": user.id, "email": user.email, "workspace_id": ws.id, "workspace_slug": ws.slug, "role": role}


async def _main() -> None:
    parser = argparse.ArgumentParser(description="Provision an AURORA V2 user and workspace.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--workspace-slug", default="aurora-primary")
    parser.add_argument("--workspace-name", default="AURORA Primary Workspace")
    parser.add_argument("--role", default="admin", choices=["admin", "analyst", "viewer"])
    parser.add_argument("--system-admin", action="store_true")
    args = parser.parse_args()

    password = os.getenv("AURORA_PROVISION_PASSWORD") or getpass.getpass("Enter password (min 8 chars): ")
    async with AsyncSessionLocal() as db:
        info = await provision_user_and_workspace(
            db,
            email=args.email,
            full_name=args.name,
            password=password,
            workspace_slug=args.workspace_slug,
            workspace_name=args.workspace_name,
            role=args.role,
            is_system_admin=args.system_admin,
        )
        print("Provisioned:", json.dumps(info, indent=2))


if __name__ == "__main__":
    asyncio.run(_main())
