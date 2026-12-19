# AURORA External Services Setup Checklist

All external providers below remain **disabled or unverified** until live credentials are provisioned. **Keep `AUTH_ALLOW_PUBLIC_REGISTRATION=false` until live SMTP email delivery and verification succeed.**

## 1. Google Cloud OAuth 2.0 / OIDC (`NOT TESTED` Live)
- [ ] Create OAuth 2.0 Web Application Client in Google Cloud Console.
- [ ] Register Authorized Redirect URI matching your exact hostname/scheme:
  - Local: `http://localhost:8000/api/v1/auth/oauth/google/callback`
  - Staging/Prod: `https://<domain>/api/v1/auth/oauth/google/callback`
- [ ] Set `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`, and matching `AUTH_FRONTEND_BASE_URL` (same hostname `localhost` vs `127.0.0.1` for `SameSite=Lax` cookies).
- [ ] Test live sign-in and verify `409 Conflict` when email matches an existing password account.

## 2. Sign in with Apple (`NOT TESTED` Live)
- [ ] Register App ID, Services ID (`APPLE_SERVICES_ID`), Team ID (`APPLE_TEAM_ID`), Key ID (`APPLE_KEY_ID`), and `.p8` private key (`APPLE_PRIVATE_KEY_PEM`) in Apple Developer Portal.
- [ ] Configure Return URL with `https://` (`APPLE_REDIRECT_URI=https://<domain>/api/v1/auth/oauth/apple/callback`).
- [ ] Verify HTTPS `form_post` callback delivers `SameSite=None; Secure` `aurora_oauth_binding` cookie.

## 3. SMTP Transactional Email (`NOT TESTED` Live)
- [ ] Provision SMTP relay credentials (`SMTP_HOST`, `SMTP_PORT=587`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_USE_TLS=true`).
- [ ] Verify real verification and password-reset emails deliver and tokens complete end-to-end before setting `AUTH_ALLOW_PUBLIC_REGISTRATION=true`.

## 4. Langfuse Observability (`NOT TESTED` Live)
- [ ] Set `LANGFUSE_ENABLED=true`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST`.
- [ ] Keep `TELEMETRY_CAPTURE_CONTENT=false` unless user/data telemetry export is explicitly approved.

## 5. GitHub Actions CI (`NOT TESTED` Hosted)
- [ ] Configure repository secrets if running live-provider checks; verify `.github/workflows/ci.yml` on GitHub-hosted runners.

## 6. AWS Staging & HTTPS (`NOT TESTED` Live)
- [ ] Provision TLS termination (ALB/CloudFront/Reverse Proxy) with `ENVIRONMENT=production` or `staging`, non-default `AUTH_SECRET_KEY` (>=32 chars), non-default PostgreSQL passwords, and `uvicorn --workers 1` (until distributed rate limiting is added).
