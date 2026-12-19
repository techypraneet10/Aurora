"""
Phase 7 Task 6 — Background Investigation Polling, Cancellation, Restart Recovery & Auth Tests.
"""
import asyncio
import uuid
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.main import app
from app.database.session import AsyncSessionLocal, set_rls_workspace_context
from app.models.audit import InvestigationRun
from app.security.provisioning import provision_user_and_workspace
from app.api.v1.endpoints.investigations import _ACTIVE_TASKS, recover_interrupted_investigations


async def _provision_user(email: str, ws_slug: str, role: str) -> tuple[str, str]:
    async with AsyncSessionLocal() as db:
        info = await provision_user_and_workspace(
            db,
            email=email,
            full_name="Phase 7 Test User",
            password="Phase7Test#2026!",
            workspace_slug=ws_slug,
            workspace_name=f"Workspace {ws_slug}",
            role=role,
        )
        return info["user_id"], info["workspace_id"]


@pytest.mark.asyncio
async def test_background_immediate_polling_cancellation_auth_and_revocation():
    _, ws_a_id = await _provision_user("p7_admin_a@aurora.local", "p7-ws-a", "admin")
    _, ws_b_id = await _provision_user("p7_admin_b@aurora.local", "p7-ws-b", "admin")
    await _provision_user("p7_viewer_a@aurora.local", "p7-ws-a", "viewer")

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client_a, AsyncClient(
        transport=transport, base_url="http://test"
    ) as client_b, AsyncClient(transport=transport, base_url="http://test") as client_v:
        # Login all three
        r_a = await client_a.post(
            "/api/v1/auth/login",
            json={"email": "p7_admin_a@aurora.local", "password": "Phase7Test#2026!", "workspace_slug": "p7-ws-a"},
        )
        assert r_a.status_code == 200
        r_b = await client_b.post(
            "/api/v1/auth/login",
            json={"email": "p7_admin_b@aurora.local", "password": "Phase7Test#2026!", "workspace_slug": "p7-ws-b"},
        )
        assert r_b.status_code == 200
        r_v = await client_v.post(
            "/api/v1/auth/login",
            json={"email": "p7_viewer_a@aurora.local", "password": "Phase7Test#2026!", "workspace_slug": "p7-ws-a"},
        )
        assert r_v.status_code == 200

        # 1. Viewer cannot create investigation
        r_v_create = await client_v.post(
            "/api/v1/investigations",
            json={"question": "What is total merchandise revenue in 2018-Q1?", "background": True},
        )
        assert r_v_create.status_code == 403

        # 2. Immediate polling after background=True must return 200 (never 404)
        r_create = await client_a.post(
            "/api/v1/investigations",
            json={
                "question": "Compare merchandise revenue across 2018-Q1 vs 2018-Q2 by customer state and identify top 5 contributors.",
                "background": True,
            },
        )
        assert r_create.status_code == 200
        run_id = r_create.json()["run_id"]

        r_poll0 = await client_a.get(f"/api/v1/investigations/{run_id}")
        assert r_poll0.status_code == 200
        assert r_poll0.json()["run_id"] == run_id

        # 3. Cross-workspace user B must get 404 (isolated)
        r_cross = await client_b.get(f"/api/v1/investigations/{run_id}")
        assert r_cross.status_code == 404

        # 4. Genuinely missing run_id must return 404
        r_missing = await client_a.get("/api/v1/investigations/run_nonexistent_999")
        assert r_missing.status_code == 404

        # 5. Wait for background completion
        status_val = r_poll0.json()["status"]
        for _ in range(40):
            if status_val in ("completed", "partial", "failed", "cancelled", "needs_clarification", "denied"):
                break
            await asyncio.sleep(0.25)
            r_poll = await client_a.get(f"/api/v1/investigations/{run_id}")
            assert r_poll.status_code == 200
            status_val = r_poll.json()["status"]
        assert status_val == "completed"

        r_res = await client_a.get(f"/api/v1/investigations/{run_id}/result")
        assert r_res.status_code == 200
        assert r_res.json()["contribution_analysis"]["reconciled"] is True

        # 6. Cancellation on a background run
        r_c2 = await client_a.post(
            "/api/v1/investigations",
            json={
                "question": "Compare merchandise revenue across 2018-Q1 vs 2018-Q2 by product category and identify top 5 contributors.",
                "background": True,
            },
        )
        assert r_c2.status_code == 200
        run_id_2 = r_c2.json()["run_id"]
        r_cancel = await client_a.post(f"/api/v1/investigations/{run_id_2}/cancel")
        assert r_cancel.status_code in (200, 409)
        for _ in range(30):
            r_st = await client_a.get(f"/api/v1/investigations/{run_id_2}")
            if r_st.json()["status"] in ("cancelled", "completed", "failed"):
                break
            await asyncio.sleep(0.2)

        # 7. Session revocation blocks subsequent polling
        r_out = await client_a.post("/api/v1/auth/logout")
        assert r_out.status_code == 200
        r_after_logout = await client_a.get(f"/api/v1/investigations/{run_id}")
        assert r_after_logout.status_code == 401


@pytest.mark.asyncio
async def test_restart_recovery_marks_stale_running_as_failed():
    uid, ws_id = await _provision_user("p7_admin_a@aurora.local", "p7-ws-a", "admin")
    stale_id = f"run_stale_{uuid.uuid4().hex[:8]}"
    async with AsyncSessionLocal() as db:
        await set_rls_workspace_context(db, ws_id)
        db.add(
            InvestigationRun(
                id=stale_id,
                workspace_id=ws_id,
                owner_user_id=uid,
                question="Stale run before restart",
                status="running",
                dialect="postgresql",
            )
        )
        await db.commit()

    _ACTIVE_TASKS.pop(stale_id, None)
    recovered = await recover_interrupted_investigations()
    assert recovered >= 1

    async with AsyncSessionLocal() as db:
        await set_rls_workspace_context(db, ws_id)
        row = (await db.execute(select(InvestigationRun).where(InvestigationRun.id == stale_id))).scalar_one()
        assert row.status == "failed"
        assert row.execution_completeness == "interrupted_by_restart"
