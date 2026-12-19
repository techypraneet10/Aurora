# Email Verification & Password Recovery Setup

AURORA issues cryptographically random, single-use, expiring tokens (`AuthActionToken`) whose SHA-256 hashes are stored in PostgreSQL.

## 1. Token Lifecycle

- **Email Verification (`email_verify`):**
  - 60-minute expiration, single-use (`used_at` timestamp).
  - Unverified accounts (`email_verified = false`) are blocked from signing in (`403 Forbidden`).
  - Existing provisioned accounts and OAuth accounts verified by provider have `email_verified = true`.
- **Password Reset (`password_reset`):**
  - 30-minute expiration, single-use.
  - `POST /api/v1/auth/forgot-password` always returns a generic `200 OK` message regardless of whether the email exists (prevents account enumeration).
  - `POST /api/v1/auth/reset-password` updates the Argon2id password hash and revokes **all** active `UserSession` records for that user (`revoked_reason="password_reset"`).

## 2. SMTP Configuration

Configure SMTP in `backend/.env`:

```env
SMTP_HOST=smtp.your-provider.com
SMTP_PORT=587
SMTP_USERNAME=<smtp-username>
SMTP_PASSWORD=<smtp-password>
SMTP_FROM_EMAIL=no-reply@your-domain.com
SMTP_USE_TLS=true
AUTH_FRONTEND_BASE_URL=http://localhost:5173
```

## 3. Honest Fallback When SMTP Is Unconfigured

AURORA **never** simulates email delivery. When `SMTP_HOST` is blank:
- `GET /api/v1/auth/capabilities` returns `"smtp_configured": false`.
- `POST /api/v1/auth/register` returns `"email_delivered": false` and `"delivery_reason": "smtp_not_configured"`.
- The UI informs the user that transactional email delivery is not configured on the server.
