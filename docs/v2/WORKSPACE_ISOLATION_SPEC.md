# AURORA V2 — Workspace Isolation & Row-Level Security Specification

## 1. Olist Dataset Clarification
The public Olist e-commerce dataset (`1,550,922` rows across 9 tables) does **not** contain enterprise tenant identifiers. AURORA V2 does not alter Olist business data or falsely represent Olist states/customers as enterprise tenants.

---

## 2. Isolation Mechanisms by Resource

| Resource | Isolation Mechanism |
|---|---|
| `investigation_runs`, `investigation_steps`, `investigation_evidence` | Application `workspace_id` filtering (`_get_workspace_run`) + PostgreSQL RLS (`investigation_runs_ws_isolation`) |
| `analysis_sessions`, `agent_execution_traces` | Application `workspace_id` filtering + PostgreSQL RLS (`analysis_sessions_ws_isolation`) |
| `dataset_permissions`, `workspace_memberships`, `security_audit_events` | Scoped by `ctx.workspace_id` in ORM queries + `aurora_analytics` denied `SELECT` |
| `validated_plans` (MCP) | Bound to `user_id` + `workspace_id` + `plan_hash` + `expires_at` |
| `synthetic_tenant_orders` (RLS verification fixture) | PostgreSQL RLS (`ENABLE ROW LEVEL SECURITY` with `app.current_workspace_id`) |

---

## 3. PostgreSQL Row-Level Security Policy
Created in Alembic migration `003_auth_rbac_rls`:
```sql
CREATE POLICY synthetic_tenant_orders_ws_isolation ON synthetic_tenant_orders
USING (workspace_id = NULLIF(current_setting('app.current_workspace_id', true), ''))
WITH CHECK (workspace_id = NULLIF(current_setting('app.current_workspace_id', true), ''));
```
- **Fail-Closed:** When `app.current_workspace_id` is unset or empty, `NULLIF(..., '')` evaluates to `NULL`, returning `0` rows.
- **Connection-Pool Safety:** Set via `SET LOCAL app.current_workspace_id = '...'` inside an explicit transaction block so pool reuse cannot leak workspace context across requests.
- **Legacy Phase 2 Migration Policy:** Pre-Phase 3 `investigation_runs` and `analysis_sessions` are assigned `workspace_id = 'ws_legacy_admin'` and `owner_user_id = 'usr_legacy_admin'`, preventing automatic exposure to new users.
