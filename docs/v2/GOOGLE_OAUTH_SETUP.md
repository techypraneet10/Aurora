# Google OAuth 2.0 / OIDC Setup Guide

AURORA supports **Continue with Google** using OpenID Connect (`openid email profile`) with PKCE (`S256`), DB-backed `state`, and `nonce` verification via `google-auth`.

## 1. Google Cloud Console Configuration

1. Open Google Cloud Console -> **APIs & Services** -> **Credentials**.
2. Create an **OAuth 2.0 Client ID** (Application type: **Web application**).
3. Add Authorized Redirect URI:
   - Local development: `http://localhost:8000/api/v1/auth/oauth/google/callback` (or `http://127.0.0.1:8000/api/v1/auth/oauth/google/callback`)
   - Staging/Production: `https://<your-domain>/api/v1/auth/oauth/google/callback`
4. Copy the Client ID and Client Secret.

## 2. Environment Variables

Set the following in `backend/.env` (never commit real secrets):

```env
GOOGLE_CLIENT_ID=<your-google-client-id>
GOOGLE_CLIENT_SECRET=<your-google-client-secret>
GOOGLE_REDIRECT_URI=http://127.0.0.1:8000/api/v1/auth/oauth/google/callback
AUTH_FRONTEND_BASE_URL=http://localhost:5173
AUTH_ALLOW_PUBLIC_REGISTRATION=true
```

## 3. Security Behavior

- **No Automatic Email Account Linking:** If a Google account's email matches an existing AURORA password account without an explicit `ExternalIdentity` link, AURORA rejects the login with `409 Conflict` to prevent account takeover.
- **Unconfigured Fallback:** When `GOOGLE_CLIENT_ID` or `GOOGLE_CLIENT_SECRET` is empty, `GET /api/v1/auth/capabilities` reports `"google_enabled": false` and the UI displays an informational policy notice.
