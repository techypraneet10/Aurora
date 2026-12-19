# AURORA V2 — Final Security Findings

## 1. Authentication, RBAC & Application Controls

- **Password hashing & sessions:** Argon2id (`argon2-cffi`), HS256 JWT with `exp`, `iss`, `aud`, `jti`, server-side `user_sessions` revocation, `HttpOnly` cookie support, CSRF origin guard on cookie-authenticated mutations (`backend/app/main.py`), and `Settings.validate_production_safety()` (`backend/app/config.py`).
- **Workspace & MCP authorization:** Server-derived `ServerAccessContext` enforced across FastAPI routes, LangGraph, Semantic Catalog, exports, and MCP stdio (`AURORA_MCP_TOKEN` read from server env, never from client arguments).
- **Verified negative tests:** Unauthenticated access, viewer privilege escalation, cross-workspace access, revoked sessions/permissions, SQL injection, and prompt injection all pass in `test_phase3_security_and_mcp.py`, `test_phase5_release_hardening.py`, and `test_phase7_background_polling.py`.
- **Phase 7 full backend pytest run:** `86 passed, 1 failed` (`test_aurora_workflow_empty_results_graceful_handling` failed solely due to Gemini Free Tier 500 RPD quota exhaustion on an open-ended LLM query).
- **Frontend dependency audit:** `cd frontend && npm audit --omit=dev` -> `found 0 vulnerabilities`.
- **Python dependency consistency:** `pip check` -> `No broken requirements found.`

## 2. PostgreSQL Role & RLS Audit

Inspected `pg_roles`, `pg_class`, and `pg_policies` on `aurora-postgres` (`127.0.0.1:5433`):
- **Least-privilege roles (`rolsuper=false, rolbypassrls=false`):** `aurora_analytics`, `aurora_app`, `aurora_ingestor`, `aurora_migrator`.
- **Runtime isolation verified in `docker-compose.prod.yml`:** Fresh isolated Compose run (`aurora-closure-rc2`) confirmed `aurora-backend-staging` runs as non-root `uid=999(aurora)`, connects as `aurora_app` (`rolsuper=False, rolbypassrls=False`), while `aurora_owner` is restricted to bootstrap/role-init services.
- **Finding — `aurora_owner` remains bootstrap superuser:** `rolsuper=true, rolcreaterole=true, rolcreatedb=true, rolbypassrls=true` for cluster bootstrap and initialization only.
- **RLS scope:** Enabled (`relrowsecurity=true`, `relforcerowsecurity=false`) on `analysis_sessions`, `investigation_runs`, and `synthetic_tenant_orders` (`*_ws_isolation` policies). The 9 Olist tables rely on application-level dataset authorization, not RLS.

## 3. `orjson==3.13.0` Vulnerability Investigation

`pip-audit` (re-verified during Phase 6 Closure) reported **4 advisories in `orjson==3.13.0`** (`fix_versions: []`, `3.13.0` remains the latest PyPI release) plus `pip 24.0` advisories in the local dev venv (`backend/Dockerfile` runs `pip install --upgrade pip` during image build):
1. `PYSEC-2026-4404` / `CVE-2026-111186` / `GHSA-gxwc-9pfr-x84p` (`orjson.dumps()` float/number buffer overflow)
2. `PYSEC-2026-4405` / `CVE-2026-111189` / `GHSA-xx49-6mph-j9xm` (`orjson.loads()` released `memoryview` UAF)
3. `PYSEC-2026-4403` / `CVE-2026-111182` / `GHSA-8w9h-qcf8-jg86` (`orjson.loads()` 64-bit key-hash collision)
4. `PYSEC-2026-4406` / `CVE-2026-120506` / `GHSA-x24x-6cph-g679` (`orjson.dumps()` nested array closing-bracket overflow)

- **Dependency path:** Transitive via `langgraph-sdk` and `langsmith` (zero direct `orjson` imports in `backend/app/`; FastAPI uses stdlib `JSONResponse`).
- **Reachability:** Not reachable via AURORA's HTTP JSON request/response parsing; theoretical exposure only if `langsmith` / `langgraph-sdk` serializes untrusted payloads.
- **Recommendation:** **Documented mitigation & explicit risk acceptance** for local/internal staging (keep `langsmith` disabled) until `orjson > 3.13.0` releases a patched wheel; **do not** certify for untrusted public multi-tenant production until patched.

## 4. Repository Secret Scan

- Scanned working tree, staged diff, and full Git history (`AIzaSy`, `sk-lf-`, `BEGIN PRIVATE KEY`).
- `954dd09` matched placeholder text `GEMINI_API_KEY=AIzaSy...` in `SettingsPage.tsx`; `5d19ab5` matched fake test fixture `AIzaSyFakeValidLengthKeyForConfigTestOnly123` in `tests/test_phase5_release_hardening.py`. **Zero real credentials found.**
