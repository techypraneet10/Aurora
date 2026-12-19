# AURORA — Phase 6.0 Baseline Audit

**Date:** 2026-12-17  
**Branch:** `feature/aurora-v2`  
**Baseline Commit:** `351ca61f214eef09f32ad79dcf65fa56e5fdadf5` (on top of `v2.0.0-rc.2` `e7f63d0`)  
**Database:** PostgreSQL 16.8 (`aurora-postgres` on `127.0.0.1:5433`, `1,550,922` rows, Alembic `004_llmops_telemetry`)

## 1. Verified Baseline State
- **Backend tests:** `74 passed, 0 failed, 0 skipped` (`173.05s`).
- **Frontend production build:** `tsc -b && vite build` succeeded in `4.52s` (`33.30 kB` entry JS, `415.07 kB` largest chunk, `0` Vite >500 kB warnings).
- **Historical benchmarks (frozen):**
  - Phase 4 Dev (`20` cases): `20/20` (`100%`)
  - Phase 4 Held-out (`60` cases): `43/60` (`71.67%`), `34/48` answerable execution accuracy, `6/12` multi-step
  - Phase 5 Release (`30` cases): `25/30` (`83.33%`), `15/20` answerable execution accuracy
  - Phase 5.1 Targeted Regression (`5` failed release cases): `3/5` (`rel_10`, `rel_12`, `rel_13`) exact match; `2/5` (`rel_16`, `rel_20`) remaining failures.
- **Security & Dependencies:** `npm audit --omit=dev` = `0` vulns; `pip-audit -r backend/requirements-lock.txt` = `4` transitive `orjson==3.13.0` advisories (`fix_versions: []`); runtime role `aurora_app` (`rolsuper=false`, `rolbypassrls=false`).
- **Unverified external systems:** Live Langfuse ingestion, hosted GitHub Actions CI, AWS staging/TLS (`NOT TESTED`).
