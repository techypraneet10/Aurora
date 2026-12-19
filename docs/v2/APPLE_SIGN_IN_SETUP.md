# Sign in with Apple Setup Guide

AURORA supports **Continue with Apple** using Apple's OIDC `form_post` callback, ES256 client-secret JWT generation, DB-backed `state` + `nonce`, and JWKS RS256 ID token verification (`https://appleid.apple.com/auth/keys`).

## 1. Apple Developer Portal Configuration

1. Register an **App ID** and a **Services ID** (e.g., `com.example.aurora.web`) with **Sign in with Apple** enabled.
2. Configure the Return URL to match `APPLE_REDIRECT_URI`:
   - `https://<your-domain>/api/v1/auth/oauth/apple/callback`
3. Create a **Sign in with Apple Key** (`.p8` private key) and record the **Key ID** and **Team ID**.

## 2. Environment Variables

```env
APPLE_SERVICES_ID=com.example.aurora.web
APPLE_TEAM_ID=<10-char-team-id>
APPLE_KEY_ID=<10-char-key-id>
APPLE_PRIVATE_KEY_PEM="-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----"
APPLE_REDIRECT_URI=https://<your-domain>/api/v1/auth/oauth/apple/callback
AUTH_FRONTEND_BASE_URL=https://<your-domain>
AUTH_ALLOW_PUBLIC_REGISTRATION=true
```

## 3. Security & Private Relay Notes

- **CSRF Exemption for Apple Callback:** Apple sends the authorization `code` via a cross-origin `POST` (`response_mode=form_post`) from `https://appleid.apple.com`. `/api/v1/auth/oauth/apple/callback` is exempt from cookie-origin checks and instead enforces single-use DB-backed `state` and `nonce` verification.
- **Hide My Email:** Apple Private Relay addresses (`@privaterelay.appleid.com`) are stored as normalized emails and mapped by immutable `(provider="apple", subject)` in `external_identities`.
- **Unconfigured Fallback:** When `APPLE_*` variables are unset, `GET /api/v1/auth/capabilities` reports `"apple_enabled": false`.
