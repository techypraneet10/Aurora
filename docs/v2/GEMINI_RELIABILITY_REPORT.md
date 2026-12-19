# AURORA V2 — Gemini Reliability & Transparent Fallback Report

## 1. Phase 0 / Phase 1 Issue Addressed

In Phase 0/1, transient Gemini HTTP `503` ("Service Unavailable") errors failed immediately without retry, and fallback SQL execution was not surfaced cleanly in API/UI telemetry.

---

## 2. Bounded Retry Implementation (`backend/app/services/gemini_client.py`)

### Configuration (`backend/app/config.py`)
- `GEMINI_MAX_RETRIES: int = 3`
- `GEMINI_TIMEOUT_S: float = 20.0`
- `GEMINI_BASE_BACKOFF_S: float = 1.0`

### Error Classification (`classify_gemini_error`)
- **Transient (Retryable):** HTTP `429`, `500`, `502`, `503`, `504`, `resource_exhausted`, `unavailable`, `bad gateway`, `service unavailable`, `gateway timeout`, `timeouterror`, `readtimeout`, `connecttimeout`, `connectionerror`, `high demand`, and Python `TimeoutError`/`ConnectionError`.
- **Permanent (No Retry):** HTTP `400`, `401`, `403`, `invalid_argument`, `permission_denied`, `unauthenticated`, `api key not valid`, `invalid api key`.

### Backoff & Deadline Enforcement
- Exponential backoff with full jitter (`base * 2^attempt + uniform(0, 0.25)`), honoring `Retry-After` response header when present.
- Every retry checks `deadline_monotonic` so retries never exceed the investigation's overall deadline.
- Every call records `last_call_telemetry` (`attempts`, `retries`, `duration_ms`, `error`, `is_transient`).

---

## 3. Transparent SQL Execution Source (`backend/app/services/sql_agent.py`)

Every SQL generation result and `StepExecutionResult` reports:
- `sql_source`: `"gemini_generated" | "gemini_corrected" | "deterministic_fallback" | "none"`
- `fallback_reason`: explicit explanation when deterministic fallback is used (e.g., transient Gemini exhaustion).
- `retry_count`: total transient retries performed.
- `gemini_calls`: total Gemini API invocations made.

Fallback SQL is never an arbitrary generic query: it is metric-specific, dialect-aware (`postgresql` vs `sqlite`), and passes the exact same `SQLValidator` pipeline. If no valid fallback exists for the requested metric, the step returns `sql_source = "none"` and an explicit failure/clarification.
