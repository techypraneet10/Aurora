import json
import re
from typing import Any, Dict, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.auth import SecurityAuditEvent

_SENSITIVE_KEYS = {
    "password",
    "password_hash",
    "token",
    "access_token",
    "refresh_token",
    "authorization",
    "secret",
    "api_key",
    "gemini_api_key",
    "postgres_password",
    "dsn",
    "cookie",
}

_SECRET_PATTERNS = [
    re.compile(r"AIza[0-9A-Za-z\-_]{20,}"),
    re.compile(r"Bearer\s+[A-Za-z0-9\-_\.]+", re.IGNORECASE),
    re.compile(r"postgresql(?:\+[a-z]+)?://[^\s\"']+", re.IGNORECASE),
]


def redact_sensitive(obj: Any) -> Any:
    """Recursively redact secrets, tokens, passwords, and DSNs from audit payloads."""
    if isinstance(obj, dict):
        cleaned: Dict[str, Any] = {}
        for k, v in obj.items():
            if any(sk in str(k).lower() for sk in _SENSITIVE_KEYS):
                cleaned[k] = "[REDACTED]"
            else:
                cleaned[k] = redact_sensitive(v)
        return cleaned
    if isinstance(obj, list):
        return [redact_sensitive(item) for item in obj]
    if isinstance(obj, str):
        val = obj
        for pat in _SECRET_PATTERNS:
            val = pat.sub("[REDACTED]", val)
        return val
    return obj


async def record_security_event(
    db: AsyncSession,
    *,
    action: str,
    resource_type: str,
    verdict: str,
    principal_id: Optional[str] = None,
    workspace_id: Optional[str] = None,
    resource_id: Optional[str] = None,
    denial_reason: Optional[str] = None,
    run_id: Optional[str] = None,
    step_id: Optional[str] = None,
    correlation_id: Optional[str] = None,
    duration_ms: Optional[float] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> SecurityAuditEvent:
    """Persist a structured, redacted security audit event."""
    safe_meta = redact_sensitive(metadata) if metadata else None
    evt = SecurityAuditEvent(
        principal_id=principal_id,
        workspace_id=workspace_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        verdict=verdict,
        denial_reason=redact_sensitive(denial_reason) if denial_reason else None,
        run_id=run_id,
        step_id=step_id,
        correlation_id=correlation_id,
        duration_ms=duration_ms,
        metadata_json=json.dumps(safe_meta) if safe_meta is not None else None,
    )
    db.add(evt)
    await db.flush()
    return evt
