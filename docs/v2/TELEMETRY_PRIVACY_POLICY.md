# AURORA V2 — Telemetry Privacy Policy

1. **Minimal Telemetry Default:** `TELEMETRY_CAPTURE_CONTENT=false` by default; raw prompts, SQL result rows, and full datasets are never sent to external telemetry.
2. **User Pseudonymization:** `pseudonymize_user_id(user_id)` hashes user IDs with SHA-256 (`16`-char hex digest) before trace persistence/export.
3. **Secret Redaction:** Every span and metadata dictionary passes through `redact_sensitive()` (`backend/app/security/audit_service.py`), stripping passwords, JWTs, `Bearer` tokens, Gemini API keys, and PostgreSQL DSNs.
4. **Workspace Isolation:** `GET /api/v1/llmops/overview` and `/traces` require authentication (`investigation:read`) and filter strictly by `workspace_id == ctx.workspace_id`.
5. **Failure Isolation:** All Langfuse/DB telemetry calls are wrapped in `try/except` so telemetry failures never break analytics execution.
