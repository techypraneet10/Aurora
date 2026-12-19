# AURORA V2 — Authentication Architecture

## 1. Design Rationale
AURORA V2 uses **Argon2id** password hashing (`argon2-cffi 25.1.0`) paired with **short-lived HS256 JWT access tokens** (`PyJWT 2.15.1`), stored in an **`HttpOnly` cookie** (`aurora_access_token`) plus in-memory Bearer header support for programmatic/MCP clients, backed by a **server-side `user_sessions` revocation table**.

Long-lived bearer tokens are **never** stored in browser `localStorage`.

---

## 2. Password Hashing (`backend/app/security/passwords.py`)
- Algorithm: **Argon2id** (`time_cost=2`, `memory_cost=65536`, `parallelism=2`, `hash_len=32`, `salt_len=16`).
- Minimum password length: `8` characters.
- Constant-time verification via `PasswordHasher.verify`.
- Generic failure response (`"Invalid email or password."`) on login failure to prevent user enumeration.

---

## 3. JWT & Session Revocation (`backend/app/security/auth_service.py`)
- Explicitly allowed algorithm: `HS256` (unsigned `alg=none` and alternate algorithms are rejected).
- Verified claims: `exp`, `iat`, `iss` (`aurora-v2-auth`), `aud` (`aurora-v2-api`), `sub` (`user_id`), `jti` (`session_id`), `ws` (`workspace_id`).
- Every authenticated request checks `UserSession` (`revoked_at IS NULL` and `expires_at > now`) and `User.is_active == True` in PostgreSQL/SQLite.
- `POST /api/v1/auth/logout` sets `UserSession.revoked_at` and clears the `aurora_access_token` cookie, immediately invalidating the token.
- `POST /api/v1/auth/login` is rate-limited (`RATE_LIMIT_LOGIN_PER_MIN = 10` per IP + email).

---

## 4. Administrative Account Provisioning
No hardcoded default production credentials exist in the codebase. Provision accounts via:
```bash
python -m app.security.provisioning \
  --email admin@example.com \
  --name "Workspace Admin" \
  --workspace-slug aurora-primary \
  --workspace-name "AURORA Primary Workspace" \
  --role admin
```
Passwords are read via `getpass` or `AURORA_PROVISION_PASSWORD`.
