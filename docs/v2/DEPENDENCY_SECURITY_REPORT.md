# AURORA V2 — Dependency Security & Lockfile Report

## 1. Lockfile Reproducibility (`requirements-lock.txt`)

- `backend/requirements-lock.txt` pins `131` packages with `pywin32==312; sys_platform == "win32"` so the lockfile resolves cleanly on both Windows development hosts and Linux containers (`python:3.12.4-slim`).
- Verified inside Linux Docker build (`aurora-backend:rc2`): `pip install --no-cache-dir -r requirements-lock.txt && pip check` succeeded with `No broken requirements found.`
- Both [backend/Dockerfile](file:///c:/Users/Praneet/OneDrive/Desktop/Documents/Aurora/Aurora/backend/Dockerfile) and [.github/workflows/ci.yml](file:///c:/Users/Praneet/OneDrive/Desktop/Documents/Aurora/Aurora/.github/workflows/ci.yml) now install from `requirements-lock.txt`.

## 2. Frontend Dependency Audit

- `npm audit --omit=dev` (frontend production dependencies): `0` vulnerabilities (`info:0, low:0, moderate:0, high:0, critical:0`).

## 3. `orjson==3.13.0` Vulnerability Investigation

`pip-audit -r backend/requirements-lock.txt` reports **4 advisories in `orjson==3.13.0`** (`fix_versions: []`):
1. `PYSEC-2026-4403` / `CVE-2026-111182` / `GHSA-8w9h-qcf8-jg86` (`orjson.loads()` key-hash collision)
2. `PYSEC-2026-4404` / `CVE-2026-111186` / `GHSA-gxwc-9pfr-x84p` (`orjson.dumps()` float/number buffer overflow)
3. `PYSEC-2026-4405` / `CVE-2026-111189` / `GHSA-xx49-6mph-j9xm` (`orjson.loads()` released `memoryview` UAF)
4. `PYSEC-2026-4406` / `CVE-2026-120506` / `GHSA-x24x-6cph-g679` (`orjson.dumps()` nested array closing-bracket overflow)

- **Dependency path:** Transitive via `langgraph-sdk` and `langsmith` (`pip show orjson`: `Required-by: langgraph-sdk, langsmith`). Zero direct `orjson` imports exist in `backend/app/`, and FastAPI uses stdlib `JSONResponse`.
- **Compensating controls & residual risk:** Keep `LANGSMITH_TRACING=false` and `LANGFUSE_ENABLED=false` unless explicitly authorized; do not pass untrusted client JSON into `orjson.loads()` or `ORJSONResponse`. Because no upstream patched wheel (`>3.13.0`) is available on PyPI at audit time, **public production deployment remains blocked pending explicit risk acceptance or upstream patch**.
