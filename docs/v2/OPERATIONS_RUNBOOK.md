# AURORA V2 — Operations Runbook

- **Liveness Probe:** `GET /api/v1/health/ping` -> `{"status": "ok", ...}`
- **Readiness Probe:** `GET /api/v1/health/ready` -> verifies `SELECT 1` and `alembic_version` (`004_llmops_telemetry`).
- **Correlation IDs:** Every response includes `X-Request-ID` header.
- **Worker Strategy:** Single Uvicorn worker (`--workers 1`) in staging so process-local rate limits and `_ACTIVE_TASKS` remain consistent.
- **Restart Recovery:** `recover_interrupted_investigations()` runs on startup in `app/main.py` lifespan, marking stale `running`/`accepted` runs as `failed` (`interrupted_by_restart`).
- **Rollback:** Roll back to V1 via `git checkout v1.0-baseline` or switch `DB_BACKEND=sqlite` in `backend/.env` (original `backend/aurora.db` preserved unmodified).
