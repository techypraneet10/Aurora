# Final Authentication Security Report

## 1. Hardening Summary

| Control | Implementation | Classification |
|---|---|---|
| OAuth Browser-Session Binding | `aurora_oauth_binding` `HttpOnly` cookie + SHA-256 `browser_binding_hash` + atomic `UPDATE ... RETURNING` | **PASS** (Mocked OAuth exchange) |
| Google OAuth 2.0 / OIDC | PKCE `S256` + `state` + `nonce` + `google-auth` ID token verification + `409` no-auto-link | **PASS** (Mocked OAuth exchange) |
| Sign in with Apple | ES256 client secret + `state` + `nonce` + JWKS RS256 verification + `SameSite=None; Secure` for HTTPS `form_post` | **PASS** (Mocked OAuth exchange) |
| Email Verification & Password Reset | SHA-256 hashed single-use `AuthActionToken`, `403` login block for unverified users, full session revocation on reset | **PASS** |
| Invitation & Account Lifecycle | Atomic `UPDATE ... WHERE accepted_at IS NULL AND expires_at > now`, recipient email enforcement (`403`), admin-only issuance (`403`) | **PASS** |
| Rate Limiting | Sliding-window per-IP/user limits on login, registration, recovery, OAuth initiation, and invitations | **PARTIAL** (Process-local; valid for single-worker staging, not distributed multi-worker) |
| Startup Config Validation | `Settings.validate_production_safety()` rejects partial Google/Apple/SMTP configs in `staging`/`production` | **PASS** |
| Dependency Vulnerability Scan | `pip check` passed; `npm audit --omit=dev` found `0` vulnerabilities; `orjson==3.13.0` is latest upstream; `pip-audit` timed out on OSV network query | **PARTIAL / BLOCKED** |
| Secret Scan | `git diff 854b63c` scanned; zero real secrets committed | **PASS** |

## 2. Rate-Limiting Scope & Multi-Worker Limitations

- `backend/Dockerfile` runs `uvicorn app.main:app --workers 1` specifically to preserve in-memory rate limiting and `_ACTIVE_TASKS` consistency.
- In horizontally scaled or multi-worker deployments, `InMemoryRateLimiter` does not share counters across processes; a shared store (such as Redis or PostgreSQL-backed counters) would be required before scaling beyond 1 worker.

## 3. Dependency & `orjson` Advisory Status

- `backend/requirements-lock.txt` pins `orjson==3.13.0`, which was verified via `pip index versions orjson` as the latest available release on PyPI. No newer upstream compatible patch exists; the previously noted transitive `orjson` advisories remain documented as a production release blocker.
- `pip-audit 2.10.1` timed out querying OSV in this environment (`BLOCKED`).
