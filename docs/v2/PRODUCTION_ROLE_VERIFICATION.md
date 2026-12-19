# AURORA V2 — Production Role & Privilege Verification

## 1. Separated PostgreSQL Roles

| Role | Purpose | Superuser | BypassRLS | CreateDB/Role | Runtime Backend Access? |
|---|---|---|---|---|---|
| `aurora_owner` | Cluster bootstrap (OID 10) & `migrate` / `role_init` one-shot jobs only | `True` (PG OID 10) | `True` | `True` | **NO** (forbidden in prod/staging) |
| `aurora_migrator` | Controlled Alembic schema migrations | `False` | `False` | `False` | **NO** |
| `aurora_ingestor` | Idempotent Olist ingestion (`COPY` + `migration_audit_logs`) | `False` | `False` | `False` | **NO** |
| `aurora_app` | Backend runtime application metadata & RLS-scoped queries | `False` | `False` | `False` | **YES** (async engine) |
| `aurora_analytics` | Restricted read-only business analytics queries (`SQLExecutor`) | `False` | `False` | `False` | **YES** (read-only sync) |

## 2. Verified Runtime Identity & Privilege Denial

- **Host & Container Async Engine (`session.py`):** Verified `SELECT current_user, session_user, rolsuper, rolbypassrls` returns `('aurora_app', 'aurora_app', False, False)`.
- **Production Startup Guard (`config.py` + `session.py`):** Rejects `POSTGRES_APP_USER` or `POSTGRES_ANALYTICS_USER` in `('aurora_owner', 'aurora_bootstrap', 'postgres')`, rejects default dev passwords, and verifies `rolsuper=false, rolbypassrls=false` on startup in `staging`/`production`.
- **RLS Enforcement:** Because `aurora_app` has `rolbypassrls=false`, PostgreSQL RLS on `investigation_runs`, `analysis_sessions`, and `synthetic_tenant_orders` is actively enforced via transaction-local `set_config('app.current_workspace_id', ..., true)` in `auth_service.py` and `investigations.py`.
- **Verified Denials:** `aurora_app` cannot `DELETE` from `orders`; `aurora_analytics` cannot read `users` or `benchmark_runs` and cannot write to Olist tables.
