# AURORA — Final Regression & Test Suite Report (Phase 7.1)

**Branch:** `feature/aurora-v2`

---

## 1. Backend Test Suite (`pytest tests/ -v`)

Executed after separating deterministic empty-result tests (`monkeypatch` controlled fixture) from simulated quota-exhaustion and unsupported-question tests in `tests/test_agent_graph.py`:

- **Total Result:** **93 passed, 2 warnings in 62.21s** (`0` failed, `0` skipped)
  - Deterministic & unit suites (`test_phase2..7`, `test_semantic_and_cardinality`, `test_analysis_service`, `test_visualizations_and_reports`, `test_dataset*`, `test_health`, `test_sql_agent`): **PASS**
  - PostgreSQL integration (`test_postgresql_integration.py`, `test_phase5_1_remediation.py`, `test_phase7_background_polling.py`, `test_phase7_metamorphic.py`): **PASS** (`1,550,922` rows, `aurora_app` non-superuser, RLS, cancellation, restart recovery)
  - Controlled workflow fixtures (`test_aurora_workflow_empty_results_graceful_handling`, `test_aurora_workflow_simulated_quota_exhaustion`, `test_aurora_workflow_unsupported_question_distinct`): **PASS**

---

## 2. Historical & Benchmark Regression Summary

| Benchmark | Cases | Latest Result | Status |
|---|---:|---|---|
| `development` | 20 | **20 / 20** (Phase 6 Closure) | **PASS** (full live-LLM re-run blocked by 500 RPD quota) |
| `phase6_fresh` (regression) | 40 | **40 / 40** (Phase 6 Closure) | **PASS** (full live-LLM re-run blocked by 500 RPD quota) |
| `release_v2` (regression) | 30 | **27 / 30** (Phase 6 Closure) | **PARTIAL** (full live-LLM re-run blocked by 500 RPD quota) |
| `held_out` (Phase 4) | 60 | `43 / 60` archived | **BLOCKED (Quota)** — 500 RPD Free Tier exhausted |
| `phase6_final_unseen` (42-case regression) | 42 | **33 / 42** (`12/12` multi-step) | **PARTIAL (Quota)** — 9 open-ended LLM cases blocked by 429 |
| `phase7_unseen_50` (50-case regression) | 50 | **50 / 50** (`dfe8606`) | **PASS** (original `47/50` on `f3af716` preserved) |
| `phase7_unseen_100` (100-case eval) | 100 | **99 / 100** (`dfe8606`) | **PASS** (`1` LLM case `u100_18` hit 429 quota) |
