# AURORA V2 — Production Security Hardening Report

## Phase 5 Hardening Additions
1. **Production Startup Validation (`Settings.validate_production_safety()`):** When `ENVIRONMENT` is `production` or `staging`, startup refuses to boot with default `AUTH_SECRET_KEY`, `DEBUG=True`, wildcard `*` CORS, default dev PostgreSQL passwords, or missing `GEMINI_API_KEY`.
2. **CSRF Origin Validation (`app/main.py`):** State-changing requests (`POST`, `PUT`, `PATCH`, `DELETE`) using `aurora_access_token` cookies without an explicit `Authorization: Bearer` header are rejected (`403`) if `Origin` is not in `cors_origins`.
3. **Non-Root Container & Nginx Headers:** `backend/Dockerfile` runs as non-root `aurora`; `frontend/nginx.conf` sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, and `client_max_body_size 2m`.
4. **PostgreSQL Network Isolation:** `docker-compose.prod.yml` places `postgres` on private `aurora_private` network with no public port mapping.
