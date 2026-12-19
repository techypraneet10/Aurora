# Authentication Deployment Verification Report

## 1. Production Compose Configuration Updates

Updated `docker-compose.prod.yml` `backend.environment` to forward:
- `AUTH_ALLOW_PUBLIC_REGISTRATION` (default `false`)
- `AUTH_ALLOW_SELF_SERVICE_WORKSPACE` (default `false`)
- `AUTH_FRONTEND_BASE_URL` (default `http://localhost:8080`)
- `RATE_LIMIT_LOGIN_PER_MIN`, `RATE_LIMIT_REGISTER_PER_MIN`, `RATE_LIMIT_RECOVERY_PER_MIN`, `RATE_LIMIT_OAUTH_PER_MIN`, `RATE_LIMIT_INVITATIONS_PER_MIN`
- `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_USE_TLS`
- `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`
- `APPLE_SERVICES_ID`, `APPLE_TEAM_ID`, `APPLE_KEY_ID`, `APPLE_PRIVATE_KEY_PEM`, `APPLE_REDIRECT_URI`

No credentials or secrets are embedded in `Dockerfile`, `docker-compose.prod.yml`, frontend bundles, or Git.

## 2. Isolated Production Compose Deployment (`aurora_iso_prod`)

Executed a fresh isolated Compose deployment (`HTTP_PORT=8081`, `ENVIRONMENT=staging`, `aurora_iso_prod_aurora_pg_staging_data` volume):
1. **PostgreSQL & Migrations:** `aurora-postgres-staging` healthy; `aurora-migrate-staging` applied `001_initial_v2` through `006_oauth_browser_binding` (`Exited 0`).
2. **Least-Privilege Roles:** `aurora-role-init-staging` (`Exited 0`) verified `aurora_analytics`, `aurora_app`, `aurora_ingestor`, and `aurora_migrator` all have `rolsuper=f`, `rolbypassrls=f`.
3. **Dataset Ingestion & Reconciliation:** `aurora-ingest-staging` migrated `1,550,922` rows across all 9 Olist tables (`Reconciliation status: PASS`).
4. **End-to-End Application Verification (`http://localhost:8081`):**
   - `POST /api/v1/auth/register` rejected with `403` when `AUTH_ALLOW_PUBLIC_REGISTRATION=false`.
   - `GET /api/v1/auth/capabilities` reported unconfigured Google/Apple/SMTP as `false`.
   - Playwright Chromium (`1440×900` desktop & `390×844` mobile) verified: Authentication Gateway, admin login, session persistence across page reload, Analytics Dashboard Olist metrics, deterministic query (`99,441`), flagship multi-step investigation (`2,858,289.74`), CSV & PDF (`%PDF`) exports, and logout (`0` page errors, `0` `AURORA V2` occurrences).
5. **Cleanup:** `docker compose -p aurora_iso_prod -f docker-compose.prod.yml --profile ingest down -v` removed all temporary containers, network, and volume cleanly without affecting `aurora-postgres` or `financial-rag-postgres`.
