# AURORA V2 — Deployment Guide (Local & Docker Staging)

## 1. Prerequisites
- Docker Engine (`29.8.1`+) & Docker Compose
- Python `3.12+` and Node.js `22+` (for local dev)
- Google Gemini API key (`GEMINI_API_KEY`)

---

## 2. Production/Staging Docker Compose (`docker-compose.prod.yml`)
1. Provide required environment variables (never commit `.env`):
   - `POSTGRES_PASSWORD`, `POSTGRES_ANALYTICS_PASSWORD`, `AUTH_SECRET_KEY` (>= 32 chars), `GEMINI_API_KEY`, `BACKEND_CORS_ORIGINS`.
2. Build and start:
   ```bash
   docker compose -f docker-compose.prod.yml up -d --build
   ```
   - `migrate` runs `alembic upgrade head` (`004_llmops_telemetry`) before `backend` starts.
   - `postgres` is isolated on private network `aurora_private` (port `5432` not published).
   - `frontend` (Nginx) serves static assets and reverse-proxies `/api/` to `backend:8000` on port `8080`.
3. Provision an admin account & ingest Olist data (first-time setup):
   ```bash
   docker exec -it aurora-backend-staging python -m app.security.provisioning --email admin@example.com --name "Admin" --role admin
   ```
4. Verify readiness: `GET http://127.0.0.1:8080/api/v1/health/ready`.
