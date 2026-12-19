# OAuth Browser-Session Binding Report

## 1. Vulnerability Addressed

During the integration audit of commit `0844df4`, `/oauth/google/start` and `/oauth/apple/start` stored `state`, `nonce`, and PKCE `code_verifier` in `oauth_states` (`OAuthStateRecord`), but did not bind the initiating user-agent to `/callback`. Without browser-session binding, an attacker could initiate an OAuth flow and trick a victim's browser into visiting `/callback?code=<attacker_code>&state=<attacker_state>` (RFC 9700 Login-CSRF).

## 2. Implemented Solution

- **Schema (`alembic/versions/006_oauth_browser_binding.py`, `app/models/auth.py`):**
  - Added `browser_binding_hash` (`VARCHAR(128)`) to `oauth_states`.
- **Initiation (`/oauth/google/start`, `/oauth/apple/start`):**
  - Generates `binding_secret = secrets.token_urlsafe(32)` and stores `SHA-256(binding_secret)` in `OAuthStateRecord.browser_binding_hash`.
  - Sets `HttpOnly` cookie `aurora_oauth_binding`:
    - **Google:** `SameSite=Lax`, `Secure=(ENVIRONMENT == "production" or https)`, `Path=/api/v1/auth/oauth/google`, `Max-Age=600`.
    - **Apple:** `SameSite=None; Secure=True` when `ENVIRONMENT == "production"`, `request.url.scheme == "https"`, or `APPLE_REDIRECT_URI` is `https://` (required for Apple's cross-origin `form_post` callback); `SameSite=Lax` in local HTTP test mode, `Path=/api/v1/auth/oauth/apple`, `Max-Age=600`.
- **Atomic Callback Validation (`_consume_oauth_state` in `app/api/v1/endpoints/auth_gateway.py`):**
  - Requires `aurora_oauth_binding` cookie (`400 Bad Request` if missing).
  - Atomically consumes state with `UPDATE oauth_states SET consumed_at = now WHERE state = :state AND provider = :provider AND consumed_at IS NULL AND expires_at > now RETURNING *`.
  - Compares `SHA-256(cookie)` against `browser_binding_hash` using `hmac.compare_digest` (`400 Bad Request` on mismatch, keeping state consumed so probing cannot replay it).
  - Clears `aurora_oauth_binding` on both success (`RedirectResponse.delete_cookie`) and error (`Set-Cookie: ... Max-Age=0`).
- **Open-Redirect Prevention:**
  - `_safe_frontend_redirect_url()` validates `AUTH_FRONTEND_BASE_URL` scheme (`http`/`https`) and host before issuing redirects.

## 3. Verification (Controlled Provider Fixtures)

Covered by `test_oauth_browser_binding_csrf_replay_and_concurrency` in `tests/test_auth_gateway.py`:
- Missing binding cookie (login-CSRF attempt): **PASS (`400`)**
- Cross-browser mismatched binding cookie: **PASS (`400`, state burned)**
- Replay after mismatch or completion: **PASS (`400`)**
- Expired `OAuthStateRecord`: **PASS (`400`)**
- Concurrent parallel callbacks with valid state + binding: **PASS (`[302, 400]` — single winner)**
