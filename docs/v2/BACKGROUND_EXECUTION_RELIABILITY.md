# AURORA — Phase 7 Background Execution & Polling Reliability Report

**Frozen Application Commit:** `f3af7160eaeae5c51b3540057732e948ca627308` (`feature/aurora-v2`)  
**Verification Suite:** `tests/test_phase7_background_polling.py` (`2 passed in 6.44s`)

---

## 1. Investigation & Root-Cause Analysis

- In `backend/app/api/v1/endpoints/investigations.py`, `create_investigation` (`POST /api/v1/investigations`) inserts `InvestigationRun` and calls `await db.commit()` **before** scheduling `_run_background_investigation` via `asyncio.create_task(...)` and returning `run_id`.
- Reproducing the earlier Playwright `404` observation revealed that the race occurred when the client switched workspaces immediately prior to submitting an investigation without awaiting `POST /api/v1/auth/switch-workspace` completion, causing `POST` and `GET` to execute under different session workspace contexts.
- In `backend/app/api/v1/endpoints/investigations.py`, `_get_workspace_run` preserves strict workspace isolation (`404 Not Found` for cross-workspace or nonexistent `run_id`) and `require_permission` enforces RBAC (`403` for `viewer`, `401` after session revocation).

---

## 2. Verified Concurrent Integration Tests (`tests/test_phase7_background_polling.py`)

| Scenario | Verified Behavior |
|---|---|
| Immediate `GET /api/v1/investigations/{run_id}` (0 ms after `POST background=True`) | Returns `200 OK` with matching `run_id` (no 404 race) |
| Background execution completion | Transitions cleanly to `completed` with `reconciled == True` |
| Cross-workspace access (`ws_b` polling `ws_a`'s `run_id`) | Returns `404 Not Found` and logs `security_audit_events` |
| Genuinely missing `run_id` (`run_nonexistent_999`) | Returns `404 Not Found` |
| `viewer` role attempting `POST /api/v1/investigations` | Returns `403 Forbidden` |
| Cancellation (`POST /{run_id}/cancel`) | Accepted cleanly (`200`/`409`) without leaving orphaned state |
| Session revocation (`POST /api/v1/auth/logout`) | Subsequent poll returns `401 Unauthorized` |
| Restart recovery (`recover_interrupted_investigations`) | Marks stale `running` DB rows without active tasks as `failed` (`interrupted_by_restart`) |
