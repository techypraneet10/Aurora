# AURORA — Final Security Remediation & Dependency Status

## 1. Runtime & Database Hardening
- Backend async runtime connects exclusively as `aurora_app` (`rolsuper=false`, `rolbypassrls=false`); `aurora_analytics` executes read-only analytics SQL (`SELECT` on Olist tables only); `validate_production_safety()` rejects `aurora_owner`/`aurora_bootstrap`/`postgres` runtime credentials in `staging`/`production`.
- Transaction-local PostgreSQL RLS (`set_config('app.current_workspace_id', ..., true)`) enforced on `investigation_runs`, `analysis_sessions`, and `synthetic_tenant_orders`.

## 2. Dependency Audit (`orjson==3.13.0`)
- Verified via `pip index versions orjson`: `3.13.0` is both the installed and latest available version on PyPI (`fix_versions: []`).
- Transitive dependency via `langgraph-sdk` and `langsmith`; zero direct `orjson` imports in `backend/app/`; FastAPI uses stdlib `JSONResponse`.
- **Compensating Controls:** Keep `LANGSMITH_TRACING=false` and `LANGFUSE_ENABLED=false`; do not pass untrusted client JSON into `orjson`. Public production deployment remains **BLOCKED** pending upstream `orjson` patch or explicit risk acceptance.
- **Frontend (`npm audit --omit=dev`):** `0` vulnerabilities.
