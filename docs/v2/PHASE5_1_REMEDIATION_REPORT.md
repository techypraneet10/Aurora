# AURORA V2 — Phase 5.1 Remediation Report

**Release Candidate:** `v2.0.0-rc.2` (branch `feature/aurora-v2`; preserves `v1.0-baseline` and `v2.0.0-rc.1`)

## Summary of Remediations

1. **PostgreSQL Runtime Least-Privilege (`config.py`, `session.py`, `auth_service.py`, `investigations.py`, `harden_postgres_roles.py`):**
   - Switched async runtime engine from `aurora_owner` to `aurora_app` (`rolsuper=false`, `rolbypassrls=false`).
   - Added startup validation rejecting `aurora_owner`/`aurora_bootstrap`/`postgres` as runtime roles in `production`/`staging`.
   - Wired transaction-local `set_config('app.current_workspace_id', ..., true)` for RLS-protected tables (`investigation_runs`, `analysis_sessions`, `synthetic_tenant_orders`) and updated `recover_interrupted_investigations()` to iterate workspace contexts without `BYPASSRLS`.
   - Added `benchmark_runs` and `investigation_traces` grants to `harden_postgres_roles.py` (`migration_audit_logs` fixed for `aurora_ingestor`).
2. **Reproducible Production Compose, Lockfile & CI (`docker-compose.prod.yml`, `backend/Dockerfile`, `requirements-lock.txt`, `.github/workflows/ci.yml`):**
   - Added `role_init` and `ingest` services, `deploy.resources.limits`, `no-new-privileges:true`, and removed `aurora_owner` credentials from the `backend` runtime service.
   - Added `; sys_platform == "win32"` to `pywin32==312` in `requirements-lock.txt` and updated `backend/Dockerfile` + `.github/workflows/ci.yml` to install `requirements-lock.txt` + `pip check`.
   - Added `?mode=ro&immutable=1` to SQLite migration/reconciliation scripts for read-only Docker bind mounts.
3. **Semantic Text-to-SQL Hardening (`models.py`, `intent_classifier.py`, `sql_validator.py`, `sql_agent.py`, `sql_and_execution.py`):**
   - Implemented `SemanticIntentContract` and `SQLValidator.validate_semantic_contract` rejecting unrequested `order_status = 'delivered'`, unrequested `seller_state`/`customer_state` grouping, and `COUNT(DISTINCT review_id)` deduplication.
   - Targeted regression on the 5 failed release cases improved from `0/5` to `3/5` (`rel_10`, `rel_12`, `rel_13` now exact match; `rel_16`, `rel_20` remain open for non-status timestamp/filter drift).
4. **Fresh Isolated Container Deployment (`aurora-audit-rc2` on `127.0.0.1:18080`):**
   - Verified end-to-end: image builds -> `postgres` -> `migrate` -> `role_init` -> `ingest` (`1,550,922` rows, `Reconciliation status: PASS`) -> `/health/ready` (`200`) -> `aurora_app` non-superuser runtime -> auth -> simple query -> flagship investigation (`+80,867.23`, `reconciled: true`) -> evidence -> CSV/PDF exports -> backend restart recovery -> clean teardown.
