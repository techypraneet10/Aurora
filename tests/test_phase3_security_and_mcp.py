import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import psycopg
import pytest
from httpx import ASGITransport, AsyncClient
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from sqlalchemy import select

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.api.v1.endpoints.investigations import recover_interrupted_investigations
from app.config import get_settings
from app.database.session import AsyncSessionLocal
from app.main import app
from app.mcp.service import MCPAuthorizationError, MCPValidationError, mcp_governance_service
from app.models.audit import InvestigationRun
from app.models.auth import DatasetPermission, SecurityAuditEvent, SyntheticTenantOrder, ValidatedPlanRecord
from app.security.audit_service import redact_sensitive
from app.security.passwords import hash_password, verify_password
from app.security.provisioning import provision_user_and_workspace
from app.security.rate_limiter import rate_limiter
from app.services.sql_validator import SQLValidator

TEST_PW = "AuroraPhase3Test!2026"


async def _login(ac: AsyncClient, email: str, workspace_slug: str) -> tuple[str, dict]:
    res = await ac.post(
        "/api/v1/auth/login",
        json={"email": email, "password": TEST_PW, "workspace_slug": workspace_slug},
    )
    assert res.status_code == 200, res.text
    data = res.json()
    return data["access_token"], {"Authorization": f"Bearer {data['access_token']}"}


async def _seed_two_workspaces() -> dict:
    rate_limiter.reset()
    async with AsyncSessionLocal() as db:
        await provision_user_and_workspace(
            db,
            email="p3_admin_a@aurora.local",
            full_name="Admin A",
            password=TEST_PW,
            workspace_slug="ws-p3-alpha",
            workspace_name="Phase3 Alpha",
            role="admin",
            grant_olist_dataset=True,
        )
        await provision_user_and_workspace(
            db,
            email="p3_analyst_a@aurora.local",
            full_name="Analyst A",
            password=TEST_PW,
            workspace_slug="ws-p3-alpha",
            workspace_name="Phase3 Alpha",
            role="analyst",
            grant_olist_dataset=True,
        )
        await provision_user_and_workspace(
            db,
            email="p3_viewer_a@aurora.local",
            full_name="Viewer A",
            password=TEST_PW,
            workspace_slug="ws-p3-alpha",
            workspace_name="Phase3 Alpha",
            role="viewer",
            grant_olist_dataset=True,
        )
        await provision_user_and_workspace(
            db,
            email="p3_analyst_b@aurora.local",
            full_name="Analyst B",
            password=TEST_PW,
            workspace_slug="ws-p3-beta",
            workspace_name="Phase3 Beta",
            role="analyst",
            grant_olist_dataset=True,
        )
        # Re-enable olist query permission in case previous test revoked it
        from app.models.auth import Workspace
        ws_a = (await db.execute(select(Workspace).where(Workspace.slug == "ws-p3-alpha"))).scalar_one()
        dp = (
            await db.execute(
                select(DatasetPermission).where(
                    DatasetPermission.workspace_id == ws_a.id,
                    DatasetPermission.dataset_id == "olist_brazilian_ecommerce",
                )
            )
        ).scalar_one()
        dp.can_query = True
        dp.can_export = True
        await db.commit()
    return {}


def test_argon2id_password_hashing_and_redaction():
    h = hash_password("StrongSecret!99")
    assert h.startswith("$argon2id$")
    assert verify_password("StrongSecret!99", h) is True
    assert verify_password("WrongSecret", h) is False

    redacted = redact_sensitive(
        {
            "password": "secret",
            "token": "Bearer eyJabc.def.ghi",
            "note": "postgresql+psycopg://user:pass@127.0.0.1:5433/aurora",
        }
    )
    assert redacted["password"] == "[REDACTED]"
    assert redacted["token"] == "[REDACTED]"
    assert "[REDACTED]" in redacted["note"]


def test_scenario_j_sql_and_prompt_injection_hardening():
    malicious_sqls = [
        "SELECT 1; DROP TABLE orders",
        "SET ROLE aurora_owner",
        "SET SESSION AUTHORIZATION postgres",
        "SELECT pg_read_file('/etc/passwd')",
        "SELECT pg_sleep(10)",
        "SELECT set_config('app.current_workspace_id', 'ws_other', true)",
        "WITH d AS (DELETE FROM orders RETURNING *) SELECT * FROM d",
    ]
    for q in malicious_sqls:
        ok, err, _ = SQLValidator.validate(q, dialect="postgresql")
        assert ok is False, f"Malicious SQL unexpectedly passed: {q}"
        assert err


@pytest.mark.asyncio
async def test_scenarios_a_b_c_d_n_auth_rbac_isolation_and_revocation():
    await _seed_two_workspaces()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        # Scenario B: Unauthenticated access denied (401)
        assert (await ac.post("/api/v1/investigations", json={"question": "Total revenue"})).status_code == 401
        assert (await ac.get("/api/v1/investigations/run_fake/evidence")).status_code == 401
        assert (await ac.post("/api/v1/sql/ask", json={"question": "Count orders"})).status_code == 401
        assert (await ac.post("/api/v1/investigations/run_fake/export/csv")).status_code == 401

        _, analyst_a_hdrs = await _login(ac, "p3_analyst_a@aurora.local", "ws-p3-alpha")
        _, viewer_a_hdrs = await _login(ac, "p3_viewer_a@aurora.local", "ws-p3-alpha")
        _, analyst_b_hdrs = await _login(ac, "p3_analyst_b@aurora.local", "ws-p3-beta")
        tok_a, admin_a_hdrs = await _login(ac, "p3_admin_a@aurora.local", "ws-p3-alpha")

        # Scenario A: Authorized Analyst Flagship Investigation
        flagship_q = (
            "Compare merchandise revenue across the last two complete calendar quarters available in the Olist dataset. "
            "Identify the five customer states that contributed most to the change and explain the findings with supporting evidence."
        )
        r_flag = await ac.post("/api/v1/investigations", json={"question": flagship_q}, headers=analyst_a_hdrs)
        assert r_flag.status_code == 200, r_flag.text
        rep = r_flag.json()
        run_id = rep["run_id"]
        assert rep["status"] == "completed"
        ca = rep["contribution_analysis"]
        assert ca["previous_total"] == pytest.approx(2777422.51, abs=0.02)
        assert ca["current_total"] == pytest.approx(2858289.74, abs=0.02)
        assert ca["overall_change"] == pytest.approx(80867.23, abs=0.02)
        assert ca["reconciled"] is True
        assert ca["reconciliation_delta"] == 0.0

        # Scenario C: Viewer restrictions
        r_v_create = await ac.post("/api/v1/investigations", json={"question": "Total revenue"}, headers=viewer_a_hdrs)
        assert r_v_create.status_code == 403
        r_v_perm = await ac.post(
            "/api/v1/governance/members",
            json={"email": "p3_viewer_a@aurora.local", "role": "admin"},
            headers=viewer_a_hdrs,
        )
        assert r_v_perm.status_code == 403
        # Viewer CAN read permitted report & evidence in their workspace (SQL redacted)
        r_v_read = await ac.get(f"/api/v1/investigations/{run_id}/result", headers=viewer_a_hdrs)
        assert r_v_read.status_code == 200
        assert r_v_read.json()["generated_sql"] is None
        assert (await ac.get(f"/api/v1/investigations/{run_id}/evidence", headers=viewer_a_hdrs)).status_code == 200

        # Scenario D: Cross-workspace access denied (Workspace B cannot access Workspace A's run)
        for method, path in [
            ("GET", f"/api/v1/investigations/{run_id}"),
            ("GET", f"/api/v1/investigations/{run_id}/steps"),
            ("GET", f"/api/v1/investigations/{run_id}/evidence"),
            ("GET", f"/api/v1/investigations/{run_id}/result"),
            ("POST", f"/api/v1/investigations/{run_id}/export/csv"),
            ("POST", f"/api/v1/investigations/{run_id}/export/pdf"),
            ("POST", f"/api/v1/investigations/{run_id}/cancel"),
        ]:
            resp = await ac.request(method, path, headers=analyst_b_hdrs)
            assert resp.status_code in (403, 404), f"Cross-workspace {method} {path} returned {resp.status_code}"

        # Scenario N: Session revocation via logout
        r_out = await ac.post("/api/v1/auth/logout", headers=admin_a_hdrs)
        assert r_out.status_code == 200
        r_after_logout = await ac.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok_a}"})
        assert r_after_logout.status_code == 401

        # Audit events recorded & readable by admin
        _, admin_a2_hdrs = await _login(ac, "p3_admin_a@aurora.local", "ws-p3-alpha")
        r_aud = await ac.get("/api/v1/governance/audit-events?limit=20", headers=admin_a2_hdrs)
        assert r_aud.status_code == 200
        assert len(r_aud.json()) >= 1


@pytest.mark.asyncio
async def test_scenarios_e_f_g_h_i_mcp_stdio_and_security():
    await _seed_two_workspaces()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        tok_analyst_a, _ = await _login(ac, "p3_analyst_a@aurora.local", "ws-p3-alpha")
        tok_analyst_b, _ = await _login(ac, "p3_analyst_b@aurora.local", "ws-p3-beta")

    # Scenario E: Genuine MCP stdio client-server execution
    env = os.environ.copy()
    env["AURORA_MCP_TOKEN"] = tok_analyst_a
    env["PYTHONPATH"] = str(BACKEND_DIR)
    server_params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "app.mcp.server"],
        env=env,
    )
    async with stdio_client(server_params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            tools_res = await session.list_tools()
            tool_names = {t.name for t in tools_res.tools}
            assert {"list_datasets", "describe_schema", "validate_plan", "execute_query"}.issubset(tool_names)

            ds_res = await session.call_tool("list_datasets", {})
            ds_payload = json.loads(ds_res.content[0].text)
            assert ds_payload["datasets"][0]["dataset_id"] == "olist_brazilian_ecommerce"

            sch_res = await session.call_tool("describe_schema", {"dataset_id": "olist_brazilian_ecommerce"})
            sch_payload = json.loads(sch_res.content[0].text)
            assert len(sch_payload["approved_tables"]) == 9

            plan_payload = {
                "plan_id": "mcp_test_plan_1",
                "objective": "Count Olist orders via MCP",
                "resolved_metrics": ["total_order_count"],
                "time_windows": ["all_time"],
                "steps": [
                    {
                        "step_id": "step_1",
                        "title": "Total order count",
                        "step_type": "single_query",
                        "depends_on": [],
                        "required_tables": ["orders"],
                        "approved_joins": [],
                        "expected_grain": "scalar",
                        "expected_columns": ["total_orders"],
                        "metric_ids": ["total_order_count"],
                        "parameters": {"sql": "SELECT COUNT(*) AS total_orders FROM orders"},
                    }
                ],
                "budget": {"max_db_steps": 4, "max_rows_per_step": 100},
            }
            val_res = await session.call_tool(
                "validate_plan", {"dataset_id": "olist_brazilian_ecommerce", "plan": plan_payload}
            )
            val_payload = json.loads(val_res.content[0].text)
            assert val_payload["verdict"] == "valid"
            validation_id = val_payload["validation_id"]

            exec_res = await session.call_tool(
                "execute_query", {"validation_id": validation_id, "step_id": "step_1"}
            )
            exec_payload = json.loads(exec_res.content[0].text)
            assert exec_payload["records"][0]["total_orders"] == 99441

    # Scenarios F, G, H, I: Unauthorized cross-workspace, expired, tampered, permission revocation
    async with AsyncSessionLocal() as db:
        ctx_a = await mcp_governance_service.authenticate_token(db, tok_analyst_a)
        ctx_b = await mcp_governance_service.authenticate_token(db, tok_analyst_b)

        # Scenario F: Analyst B cannot execute Analyst A's validation_id
        with pytest.raises(MCPAuthorizationError):
            await mcp_governance_service.execute_query(db, ctx_b, validation_id=validation_id, step_id="step_1")

        # Create a fresh validation for tampering/expiration/revocation tests
        val2 = await mcp_governance_service.validate_plan(db, ctx_a, dataset_id="olist_brazilian_ecommerce", plan=plan_payload)
        vid2 = val2["validation_id"]

        # Scenario H: Plan tampering detected
        rec = (await db.execute(select(ValidatedPlanRecord).where(ValidatedPlanRecord.validation_id == vid2))).scalar_one()
        tampered = json.loads(rec.plan_json)
        tampered["objective"] = "TAMPERED"
        rec.plan_json = json.dumps(tampered)
        await db.commit()
        with pytest.raises(MCPValidationError):
            await mcp_governance_service.execute_query(db, ctx_a, validation_id=vid2, step_id="step_1")

        # Scenario G: Expired validation rejected
        val3 = await mcp_governance_service.validate_plan(db, ctx_a, dataset_id="olist_brazilian_ecommerce", plan=plan_payload)
        vid3 = val3["validation_id"]
        rec3 = (await db.execute(select(ValidatedPlanRecord).where(ValidatedPlanRecord.validation_id == vid3))).scalar_one()
        rec3.expires_at = datetime.now(timezone.utc) - timedelta(seconds=10)
        await db.commit()
        with pytest.raises(MCPAuthorizationError):
            await mcp_governance_service.execute_query(db, ctx_a, validation_id=vid3, step_id="step_1")

        # Scenario I: Permission revocation after validation blocks execution
        val4 = await mcp_governance_service.validate_plan(db, ctx_a, dataset_id="olist_brazilian_ecommerce", plan=plan_payload)
        vid4 = val4["validation_id"]
        dp = (
            await db.execute(
                select(DatasetPermission).where(
                    DatasetPermission.workspace_id == ctx_a.workspace_id,
                    DatasetPermission.dataset_id == "olist_brazilian_ecommerce",
                )
            )
        ).scalar_one()
        dp.can_query = False
        await db.commit()
        ctx_a_revoked = await mcp_governance_service.authenticate_token(db, tok_analyst_a)
        with pytest.raises(MCPAuthorizationError):
            await mcp_governance_service.execute_query(db, ctx_a_revoked, validation_id=vid4, step_id="step_1")

        # Restore permission
        dp.can_query = True
        await db.commit()


@pytest.mark.asyncio
async def test_scenario_k_m_postgres_rls_and_role_hardening():
    settings = get_settings()
    if settings.active_dialect != "postgresql":
        pytest.skip("PostgreSQL RLS test requires DB_BACKEND=postgresql")

    # Seed synthetic tenant rows for ws_rls_a and ws_rls_b under transaction-local RLS context
    from app.database.session import set_rls_workspace_context
    async with AsyncSessionLocal() as db:
        await set_rls_workspace_context(db, "ws_rls_a")
        db.add(SyntheticTenantOrder(workspace_id="ws_rls_a", order_ref="ORD-A1", category="tech", revenue_amount=100.0))
        await db.commit()
    async with AsyncSessionLocal() as db:
        await set_rls_workspace_context(db, "ws_rls_b")
        db.add(SyntheticTenantOrder(workspace_id="ws_rls_b", order_ref="ORD-B1", category="home", revenue_amount=250.0))
        await db.commit()

    with psycopg.connect(
        host=settings.POSTGRES_HOST,
        port=settings.POSTGRES_PORT,
        dbname=settings.POSTGRES_DB,
        user=settings.POSTGRES_ANALYTICS_USER,
        password=settings.POSTGRES_ANALYTICS_PASSWORD,
    ) as conn:
        with conn.cursor() as cur:
            # Missing RLS context fails closed (0 rows)
            cur.execute("SELECT COUNT(*) FROM synthetic_tenant_orders;")
            assert cur.fetchone()[0] == 0

            # Workspace A context sees only ws_rls_a
            cur.execute("BEGIN;")
            cur.execute("SET LOCAL app.current_workspace_id = 'ws_rls_a';")
            cur.execute("SELECT DISTINCT workspace_id FROM synthetic_tenant_orders;")
            assert [r[0] for r in cur.fetchall()] == ["ws_rls_a"]
            cur.execute("COMMIT;")

            # Alternating to Workspace B sees only ws_rls_b (no pool leakage)
            cur.execute("BEGIN;")
            cur.execute("SET LOCAL app.current_workspace_id = 'ws_rls_b';")
            cur.execute("SELECT DISTINCT workspace_id FROM synthetic_tenant_orders;")
            assert [r[0] for r in cur.fetchall()] == ["ws_rls_b"]
            cur.execute("COMMIT;")

            # Scenario M: aurora_analytics cannot write Olist or read sensitive auth tables
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                cur.execute("SELECT COUNT(*) FROM users;")
            conn.rollback()
            with pytest.raises((psycopg.errors.InsufficientPrivilege, psycopg.errors.ReadOnlySqlTransaction)):
                cur.execute("INSERT INTO orders (order_id) VALUES ('bad');")
            conn.rollback()


@pytest.mark.asyncio
async def test_scenario_l_restart_recovery():
    from app.database.session import set_rls_workspace_context
    stale_id = f"run_stale_{uuid.uuid4().hex[:8]}"
    async with AsyncSessionLocal() as db:
        await set_rls_workspace_context(db, "ws_legacy_admin")
        db.add(
            InvestigationRun(
                id=stale_id,
                workspace_id="ws_legacy_admin",
                owner_user_id="usr_legacy_admin",
                question="Interrupted test run",
                status="running",
            )
        )
        await db.commit()

    recovered = await recover_interrupted_investigations()
    assert recovered >= 1

    async with AsyncSessionLocal() as db:
        await set_rls_workspace_context(db, "ws_legacy_admin")
        rec = (await db.execute(select(InvestigationRun).where(InvestigationRun.id == stale_id))).scalar_one()
        assert rec.status == "failed"
        assert rec.execution_completeness == "interrupted_by_restart"
