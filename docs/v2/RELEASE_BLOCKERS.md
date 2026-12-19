# AURORA V2 — Release Blockers (Updated Phase 5.1)

## Resolved in Phase 5.1 (`v2.0.0-rc.2`)
- ~~Production backend receives `aurora_owner` credentials~~ -> **RESOLVED** (`session.py` + `docker-compose.prod.yml` use `aurora_app` + `aurora_analytics`; `validate_production_safety()` rejects superuser runtime roles).
- ~~Production Compose lacks role initialization, ingestion, and resource limits~~ -> **RESOLVED** (`role_init`, `ingest`, `deploy.resources.limits`, and `no-new-privileges:true` verified in `aurora-audit-rc2`).
- ~~Docker & CI do not use `requirements-lock.txt`~~ -> **RESOLVED** (`pywin32; sys_platform == "win32"`, `backend/Dockerfile`, and `.github/workflows/ci.yml` aligned and verified on Linux).
- ~~Architecture docs overstate graph nodes & planner autonomy~~ -> **RESOLVED** (`README.md` updated to 7 sequential nodes / 9 logical stages + deterministic templates).
- ~~Olist dataset attribution missing~~ -> **RESOLVED** (`DATASET_LICENSE_AND_ATTRIBUTION.md` + `README.md` `CC BY-NC-SA 4.0` attribution).

## Remaining Blockers Before Public Production / GitHub Push
1. **Unverified External Infrastructure (`NOT TESTED`):** Live Langfuse ingestion, hosted GitHub Actions CI execution, and AWS staging + ALB/TLS deployment.
2. **4 Unpatched `orjson==3.13.0` Advisories (`fix_versions: []`):** Transitive via `langgraph-sdk`/`langsmith`; requires explicit risk acceptance or upstream patch before public production.
3. **GitHub Publication Decisions (Pending User Authorization):**
   - Historical `backend/data/olist/*.csv` blobs (`58.44 MB` `olist_geolocation_dataset.csv`) in `954dd09`/`dc8074d` (see `GIT_PUBLICATION_OPTIONS.md`).
   - Root `LICENSE` confirmation from project authors / internship organization.
4. **Remaining NL2SQL Non-Status Filter Drift:** `2/5` targeted regression cases (`rel_16`, `rel_20`) still exhibit non-`delivered` filter/timestamp drift.
