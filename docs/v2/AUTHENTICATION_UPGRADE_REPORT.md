# AURORA Authentication Gateway Upgrade Report

**Branch:** `feature/aurora-auth-gateway`  
**Base Commit:** `854b63c` (`feature/aurora-v2`)  
**Migration Revision:** `005_auth_gateway`

## 1. Summary of Changes

AURORA's authentication portal has been upgraded from a single login form into a split-screen **Authentication Gateway** preserving the blue-and-white AURORA brand identity while adding standards-compliant registration, email verification, password reset, Google OAuth 2.0/OIDC, Sign in with Apple, and controlled workspace onboarding.

### Backend (`Aurora/backend`)
- **Database Schema (`app/models/auth.py`, `alembic/versions/005_auth_gateway_and_onboarding.py`):**
  - Added `email_verified` and `email_verified_at` to `users` (existing accounts preserved with `email_verified=true`).
  - Added `external_identities`, `auth_action_tokens`, `oauth_state_records`, and `workspace_invitations` tables with `aurora_app` least-privilege DML grants.
- **Security Services:**
  - `app/security/email_service.py`: Cryptographically random single-use `AuthActionToken` issuance/consumption (SHA-256 hashed at rest) and optional SMTP delivery. Never simulates delivery when SMTP is unconfigured.
  - `app/security/oauth_service.py`: Google OAuth 2.0 / OIDC (PKCE S256 + `state` + `nonce` + `google-auth` ID token verification) and Sign in with Apple (ES256 client secret + `state` + `nonce` + JWKS RS256 verification).
- **Endpoints (`app/api/v1/endpoints/auth.py`, `app/api/v1/endpoints/auth_gateway.py`):**
  - `GET /api/v1/auth/capabilities`
  - `POST /api/v1/auth/register` (gated by `AUTH_ALLOW_PUBLIC_REGISTRATION`, default `false`)
  - `POST /api/v1/auth/verify-email` & `POST /api/v1/auth/resend-verification`
  - `POST /api/v1/auth/forgot-password` & `POST /api/v1/auth/reset-password` (revokes all active sessions)
  - `GET /api/v1/auth/oauth/google/start` & `GET /api/v1/auth/oauth/google/callback`
  - `GET /api/v1/auth/oauth/apple/start` & `POST /api/v1/auth/oauth/apple/callback` (exempt from cookie-origin CSRF check because Apple uses cross-origin `form_post` validated by DB-backed `state` + `nonce`)
  - `GET /api/v1/auth/onboarding/status`, `POST /api/v1/auth/onboarding/create-workspace` (gated by `AUTH_ALLOW_SELF_SERVICE_WORKSPACE`, default `false`), `POST /api/v1/auth/invitations`, `POST /api/v1/auth/onboarding/accept-invite`, `POST /api/v1/auth/onboarding/logout`

### Frontend (`Aurora/frontend`)
- `src/components/LoginScreen.tsx`: Split-screen AURORA Authentication Gateway with `gateway`, `login`, `register`, `verify-email`, `forgot-password`, and `reset-password` views, accessible focus states, `prefers-reduced-motion` support, and zero `AURORA V2` branding.
- `src/components/WorkspaceOnboarding.tsx`: Handles authenticated users with zero workspace memberships via `aurora_onboarding_token` (accept invitation token, or create workspace when policy permits).
- `src/services/api.ts` & `src/types/index.ts`: Typed client methods and response interfaces for all gateway & onboarding endpoints.

## 2. Verification Status

| Capability | Status | Notes |
|---|---|---|
| Email registration, verification & login enforcement | **VERIFIED** | Covered by `tests/test_auth_gateway.py` |
| Forgot password, reset & session revocation | **VERIFIED** | Covered by `tests/test_auth_gateway.py` |
| Google OAuth state/nonce/PKCE & no-auto-link (`409`) | **VERIFIED (Mocked Provider)** | Token exchange mocked; live Google OAuth requires real `GOOGLE_*` credentials |
| Apple Sign-In `form_post` & private relay | **VERIFIED (Mocked Provider)** | Token exchange & JWKS mocked; live Apple Sign-In requires Apple Developer credentials |
| Workspace onboarding & admin invitations | **VERIFIED** | Covered by `tests/test_auth_gateway.py` + Playwright |
| Live SMTP email delivery | **IMPLEMENTED BUT NOT TESTED** | No SMTP server configured in local environment |
| Full backend regression suite | **VERIFIED** | `102 passed` in `pytest tests/` |
| Frontend production build | **VERIFIED** | `npm run build` succeeded cleanly |
