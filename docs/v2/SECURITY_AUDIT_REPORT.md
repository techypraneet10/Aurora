# AURORA V2 — Security Audit & Redaction Report

## 1. Security Audit Event Schema (`security_audit_events`)
Implemented in `backend/app/models/auth.py` and `backend/app/security/audit_service.py`:
- `event_id`, `timestamp`, `principal_id`, `workspace_id`, `action`, `resource_type`, `resource_id`, `verdict` (`allow | deny | error`), `denial_reason`, `run_id`, `step_id`, `correlation_id`, `duration_ms`, `metadata_json`.

## 2. Audited Actions
- Login success & failure, logout/session revocation, workspace switching
- Workspace membership & dataset permission updates
- Investigation creation, cancellation, evidence access, CSV/PDF exports
- MCP `list_datasets`, `describe_schema`, `validate_plan`, `execute_query`
- All RBAC & cross-workspace authorization denials

## 3. Redaction Policy (`redact_sensitive`)
Automatically replaces values for keys containing `password`, `token`, `authorization`, `secret`, `api_key`, `dsn`, `cookie` with `[REDACTED]`, and scrubs Gemini API keys (`AIza...`), `Bearer ...` headers, and `postgresql://...` DSNs from string fields.

## 4. Access & Limitations
- Only workspace `admin` users (`audit:read`) can query `GET /api/v1/governance/audit-events`, scoped strictly to `ctx.workspace_id`.
- Audit logs are standard relational rows in PostgreSQL/SQLite; AURORA V2 does not claim cryptographic tamper-proof WORM logging.
