# AURORA V2 — Phase 3 Security Architecture & Threat Model

## 1. System Inventory (Pre-Hardening Audit)

### 1.1 FastAPI Routes Inventory (`backend/app/api/v1/endpoints/`)
| Prefix | Module | Endpoints | Sensitivity |
|---|---|---|---|
| `/api/v1/health` | `health.py` | `GET /health`, `GET /health/ping` | Public liveness/minimal status (strip internal paths/config) |
| `/api/v1/dataset` | `dataset.py` | `GET /status`, `/tables`, `/schema`, `/preview/{table_name}`, `/summary`, `POST /ingest`, `GET /catalog`, `/catalog/metrics`, `/catalog/resolve`, `/drift` | High (schema discovery, raw row previews, ingestion trigger) |
| `/api/v1/analytics` | `analytics.py` | `GET /overview`, `/summary`, `/clustering`, `/orders` | High (aggregated business metrics & raw order rows) |
| `/api/v1/analysis` | `analysis.py` | `POST /insights`, `/visualization`, `/export/csv`, `/export/pdf` | High (analytics & exports) |
| `/api/v1/agents` | `agents.py` | `POST /run`, `GET /sessions`, `GET /sessions/{session_id}` | High (legacy V1 LangGraph SQL execution & session history) |
| `/api/v1/investigations` | `investigations.py` | `POST ""`, `GET ""`, `GET /{run_id}`, `POST /{run_id}/clarify`, `GET /{run_id}/result`, `GET /{run_id}/plan`, `GET /{run_id}/steps`, `GET /{run_id}/evidence`, `POST /{run_id}/cancel`, `POST /{run_id}/export/{fmt}` | Critical (multi-step execution, SQL, evidence, exports, cancellation) |
| `/api/v1/sql` | `sql.py` | `POST /ask`, `POST /validate`, `GET /suggested-questions` | Critical (NL2SQL generation & validation) |

### 1.2 Database Connections, Caches & Background Tasks
- **Connections:** `AsyncSessionLocal` (app metadata & Alembic), `sql_executor` (`aurora_analytics` read-only psycopg / SQLite `?mode=ro`).
- **Pre-Phase 3 Gap:** `aurora_owner` had `rolsuper=True, rolcreaterole=True, rolcreatedb=True, rolbypassrls=True`.
- **Caches:** `_PROMPT_CACHE` in `gemini_client.py` (keyed by prompt hash; must not cache across different authorization scopes/schemas), `dataset_service` CSV cache.
- **Background Tasks:** `_ACTIVE_TASKS: Dict[str, asyncio.Task]` in `investigations.py` (in-memory only; lost on restart, leaving DB runs stuck in `running`).

---

## 2. Trust Boundaries

```mermaid
flowchart LR
    C["Untrusted Client / Browser / External MCP Client"] -->|"TB1: AuthN (JWT + Session Check)"| API["FastAPI / MCP Server"]
    API -->|"TB2: Server-Derived AccessContext + RBAC"| AUTHZ["Authorization Service"]
    AUTHZ -->|"TB3: Workspace-Scoped Catalog & Plan Integrity"| LG["LangGraph V2 / SQLValidator"]
    LG -->|"TB4: Parameterized Read-Only SQL + RLS Session Context"| PG[("PostgreSQL 16.8\naurora_analytics / aurora_app")]
```

- **TB1 (Client -> API/MCP):** All tokens, cookies, headers, query parameters, natural-language questions, and MCP tool arguments are untrusted.
- **TB2 (API/MCP -> Authorization Service):** Identity and workspace membership are resolved strictly server-side from verified JWT + active DB session + `workspace_memberships`. Client-supplied `AccessContext` or `user_id`/`role` arguments are ignored/rejected.
- **TB3 (Authorization -> LLM/Planner/Validator):** Gemini receives only `AccessContext`-filtered catalog metadata; LLM-generated SQL is treated as untrusted and validated deterministically by `SQLValidator` before execution.
- **TB4 (Application -> PostgreSQL):** Analytics queries execute via `aurora_analytics` (non-superuser, `NOBYPASSRLS`, explicit `READ ONLY` transactions, `statement_timeout`), and application-owned workspace tables are protected by PostgreSQL Row-Level Security (`FORCE ROW LEVEL SECURITY`) + transaction-local `SET LOCAL app.current_workspace_id`.

---

## 3. Threat Model & Mitigations

| # | Threat | Attack Vector | Mitigation Enforced in Phase 3 |
|---|---|---|---|
| 1 | **Unauthenticated access** | Calling `/investigations`, `/sql`, `/dataset`, `/analytics`, `/agents`, or MCP without credentials | Enforce `get_current_access_context` dependency on all protected FastAPI routes (`401`) and bearer/session auth on MCP |
| 2 | **Broken Object-Level Authorization (BOLA)** | Accessing `/investigations/{run_id}/*` or `/agents/sessions/{id}` across users/workspaces | Scope every query by `workspace_id` + PostgreSQL RLS + ownership checks (`403`/`404`) |
| 3 | **Cross-workspace data leakage** | Reading runs, steps, evidence, exports, or synthetic tenant rows from Workspace A while in Workspace B | Workspace isolation in ORM queries, PostgreSQL RLS (`aurora_app`), and connection-pool `RESET`/transaction-local `SET LOCAL` |
| 4 | **Privilege escalation** | Viewer executing SQL/investigations, or Analyst modifying permissions, or `aurora_analytics` escalating to `aurora_owner` | Granular permission matrix (`workspace:manage`, `investigation:create`, etc.), non-superuser PostgreSQL roles, `NOINHERIT`/`REVOKE` hardening |
| 5 | **SQL injection** | Crafted filter strings or malicious SQL in `/sql/validate` or generated SQL | Bound parameters (`%(param)s`), SQLGlot AST single-statement read-only validation, function allowlist, blocked `SET`/`ROLE`/`COPY`/file functions |
| 6 | **Prompt injection** | NL input or DB text instructing Gemini to ignore auth, leak secrets, or dump hidden tables | Schema discovery filters unauthorized tables before Gemini; deterministic `SQLValidator` & `AccessContext` enforce policy outside the LLM |
| 7 | **Unauthorized schema discovery** | Calling `/dataset/catalog`, `/schema`, `/drift`, or MCP `describe_schema` for unpermitted datasets | `SemanticCatalogService` filters datasets, tables, columns, metrics, and drift reports by `AccessContext.authorized_datasets` |
| 8 | **Malicious MCP requests** | Tampering with validated plan SQL/params, replaying expired `validation_id`, or spoofing `workspace_id` in tool args | `validate_plan` binds HMAC/DB hash of exact plan + `user_id` + `workspace_id` + versions + TTL; `execute_query` rechecks all before running |
| 9 | **Token theft & replay** | Reusing logged-out or stolen tokens | Short-lived HS256 JWT access tokens (`jti`, `iss`, `aud`, `exp`) backed by `user_sessions` revocation table; logout revokes session immediately |
| 10 | **Unauthorized result exports** | Viewer or cross-workspace user calling `POST /export/{fmt}` | Require `report:export` permission and workspace ownership verification before CSV/PDF generation |
| 11 | **Sensitive info in logs** | Logging passwords, JWTs, DB DSNs, or Gemini keys | Redaction helper in `audit_service.py` strips secrets/tokens/passwords from security audit payloads and error responses |
| 12 | **Resource exhaustion** | Flood of logins, investigations, or huge row queries | Process-local rate limiter (`429`), `max_db_steps <= 4`, `max_rows <= 500`, `statement_timeout`, and concurrency caps |
| 13 | **Cancellation abuse** | User A cancelling Workspace B's or another user's investigation | Require `investigation:cancel` + workspace ownership (Admin: workspace-wide; Analyst: own runs only) |
| 14 | **Stale authorization decisions** | Using a previously validated plan after dataset permission or membership is revoked | `execute_query` and Stage 6 re-verify live `AccessContext` permissions from DB prior to execution |
| 15 | **Background execution after revocation** | Background task continues executing after user deactivation or permission revocation | Background worker rechecks `user.is_active` and live workspace permissions before step execution and marks `denied` if revoked |
