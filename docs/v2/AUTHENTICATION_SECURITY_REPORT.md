# Authentication Security Report

## 1. Controls Implemented & Verified

- **Password Hashing:** Argon2id (`argon2-cffi`) for all password registrations and resets; minimum 8-character policy enforced via Pydantic.
- **Token Storage:** Verification, password-reset, and workspace invitation tokens are generated with `secrets.token_urlsafe(32)` / `secrets.token_urlsafe(24)` and stored only as SHA-256 hashes in `auth_action_tokens` and `workspace_invitations`.
- **OAuth 2.0 / OIDC Hardening:**
  - PKCE `S256` code verifier/challenge for Google OAuth.
  - Single-use DB-backed `OAuthStateRecord` with `state`, `nonce`, and 10-minute expiration.
  - Explicit `409 Conflict` when an OAuth email matches an existing password account (no silent email-based account linking).
- **Session & CSRF Protection:**
  - `aurora_access_token` and `aurora_onboarding_token` issued as `HttpOnly`, `SameSite=Lax` cookies (`Secure=true` in `production`).
  - Password reset revokes all active `UserSession` records for the user.
  - Origin validation on state-changing requests carrying session/onboarding cookies without Bearer auth (`403 Forbidden` on mismatched `Origin`).
- **Rate Limiting:**
  - Per-IP/email rate limiting on registration (`RATE_LIMIT_REGISTER_PER_MIN`) and recovery (`RATE_LIMIT_RECOVERY_PER_MIN`) returning `429 Too Many Requests`.
- **Controlled Onboarding & RBAC:**
  - Default-closed policies: `AUTH_ALLOW_PUBLIC_REGISTRATION=false`, `AUTH_ALLOW_SELF_SERVICE_WORKSPACE=false`.
  - Invitation issuance (`POST /api/v1/auth/invitations`) restricted to workspace `admin` role (`403` for `analyst`/`viewer`).
  - Invitation acceptance enforces exact email match (`403` on mismatch).
- **Security Audit Logging:** All registration, verification, login, OAuth, onboarding, invitation, and denial events are recorded in `security_audit_events`.

## 2. Automated Security Test Results

Executed `backend\.venv\Scripts\python.exe -m pytest tests/test_auth_gateway.py -v` and full `tests/`:
- `tests/test_auth_gateway.py`: **9 passed, 0 failed**.
- Full backend regression suite (`tests/`): **102 passed, 0 failed, 0 skipped**.

## 3. Residual Limitations

1. Live Google OAuth, Apple Sign-In, and SMTP email delivery were verified with mocked provider exchanges / local SMTP-unconfigured mode because live external provider credentials are not provisioned in this environment.
2. Rate limiting remains process-local (in-memory sliding window).
