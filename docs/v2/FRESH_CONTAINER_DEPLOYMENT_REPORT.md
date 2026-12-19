# AURORA V2 — Fresh Isolated Container Deployment Report

**Compose Project:** `aurora-audit-rc2` (`docker-compose.prod.yml`)  
**Host Port:** `18080` (non-conflicting; active dev `aurora-postgres` on `5433` and `financial-rag-postgres` on `5432` untouched)

## Verified Deployment Sequence

1. **Image Builds (`aurora-backend:rc2`, `aurora-frontend:rc2`):** Built cleanly on Linux `python:3.12.4-slim` and `node:22.12-alpine` + `nginx:1.27-alpine` using `backend/requirements-lock.txt` (`pywin32` skipped via `sys_platform == "win32"`) and `pip check` (`No broken requirements found.`).
2. **PostgreSQL & Initialization:** `postgres` (`postgres:16.8-alpine`) -> `migrate` (`alembic upgrade head` -> `004_llmops_telemetry`) -> `role_init` (`harden_postgres_roles.py`).
3. **Idempotent Ingestion & Reconciliation (`ingest` profile):**
   - Verified SHA-256 checksums for 10 source CSVs.
   - Migrated **1,550,922** records across 9 Olist tables from read-only `:ro&immutable=1` SQLite mount.
   - `reconcile_sqlite_postgres.py`: `Reconciliation status: PASS`.
4. **Runtime & Nginx Verification (`http://127.0.0.1:18080`):**
   - `GET /api/v1/health/ready`: `200 OK` (`{"status":"ready","dialect":"postgresql","migration_revision":"004_llmops_telemetry"}`).
   - Container user: `uid=999(aurora) gid=999(aurora)` (non-root); `POSTGRES_USER` absent from `backend` env; `CONTAINER_ASYNC_ROLE: ('aurora_app', 'aurora_app', False, False)`.
   - Auth login, simple query (`99,441` orders), flagship 3-step investigation (`80867.23`, `reconciled: true`), evidence retrieval (`2` records), CSV export (`1,533` bytes), PDF export (`5,908` bytes), and backend restart recovery (`RESTART_RECOVERY: run_4d91616a6948 completed`) all succeeded.
5. **Cleanup:** `docker compose -p aurora-audit-rc2 --profile ingest down -v --remove-orphans` removed all temporary containers, volume, and network cleanly.
