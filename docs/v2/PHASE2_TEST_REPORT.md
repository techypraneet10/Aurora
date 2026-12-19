# AURORA V2 — Phase 2 Test & Verification Report

## 1. Backend Regression & Integration Test Suite

Executed via `.venv\Scripts\pytest.exe tests/ -v` against active PostgreSQL 16.8 (`127.0.0.1:5433`, `aurora-postgres`, Alembic `002_investigation_v2 (head)`):

- **Total Tests Collected:** `55`
- **Passed:** `55` (`100%`)
- **Failed:** `0`
- **Skipped:** `0`
- **Duration:** `124.81s` (`0:02:04`)

### Breakdown by Test Suite
| Test File | Scope | Result |
|---|---|---|
| `tests/test_agent_graph.py` | V1 6-node LangGraph workflow & live Gemini benchmarks | `8 passed` |
| `tests/test_analysis_service.py` | Pandas statistical summaries, trends, anomalies, API | `5 passed` |
| `tests/test_dataset.py` | Dataset summary, analytics overview, clustering | `3 passed` |
| `tests/test_dataset_endpoints.py` | Dataset status, tables, schema, preview, overview API | `5 passed` |
| `tests/test_health.py` | Health and ping endpoints | `2 passed` |
| `tests/test_phase2_investigations.py` | Intent classifier, DAG cycles/budgets, writable CTEs, 503 retry/fallback, zero-denominator, numerical claim validation, status transitions, Flagship + Scenarios A–I | `9 passed` |
| `tests/test_postgresql_integration.py` | PostgreSQL connectivity, 1,550,922 row counts, Sept 2016 precision, read-only role write blocking, live NL2SQL | `4 passed` |
| `tests/test_semantic_and_cardinality.py` | Semantic Catalog v2.0.0, metric resolution, unsafe join rejection, CTE pre-aggregation, inflation regression, metadata API | `7 passed` |
| `tests/test_sql_agent.py` | SQLGlot validator, read-only executor safety/limits, SQL endpoints | `6 passed` |
| `tests/test_visualizations_and_reports.py` | Chart selection, CSV export, PDF report export | `6 passed` |

---

## 2. Live PostgreSQL Flagship Investigation & Scenarios A–D

Executed via `docs/v2/evaluation/run_phase2_flagship_eval.py` (results saved in `docs/v2/evaluation/phase2_flagship_pg_results.json`):

### Flagship Investigation
> *"Compare merchandise revenue across the last two complete calendar quarters available in the Olist dataset. Identify the five customer states that contributed most to the change and explain the findings with supporting evidence."*

- **Run ID:** `run_300a8041a26c`
- **Status:** `completed` (`steps_succeeded = 3/3`)
- **2018-Q1 Merchandise Revenue:** `R$ 2,777,422.51` (`21,102` orders) — exact match to reference PostgreSQL SQL
- **2018-Q2 Merchandise Revenue:** `R$ 2,858,289.74` (`19,947` orders) — exact match to reference PostgreSQL SQL
- **Overall Change:** `R$ +80,867.23` (`+2.91%`)
- **State Contribution Reconciliation:** `reconciled = True`, `reconciliation_delta = 0.0`
- **Top 5 Customer State Contributors (by `|change|`):**
  1. `SP`: `R$ +105,815.03`
  2. `MG`: `R$ -21,649.74`
  3. `PR`: `R$ +13,860.64`
  4. `PE`: `R$ -8,965.28`
  5. `PA`: `R$ -7,803.34`
- **Exports:** CSV (`1,533` bytes), PDF (`5,883` bytes)

### Stage-by-Stage Performance Measurements (`run_300a8041a26c`)
| Stage | Name | Duration (ms) |
|---|---|---:|
| 1 | `intent_classifier` | `0.74` |
| 2 | `semantic_schema_discovery` | `930.96` |
| 3 | `investigation_planner` | `0.37` |
| 4 | `sql_generation` | `1026.31` |
| 5 | `deterministic_validation` | `1.00` |
| 6 | `secure_execution` | `1103.51` |
| 7 | `deterministic_statistics` | `45.97` |
| 8 | `evidence_and_insights` | `1.99` |
| 9 | `investigation_reporter` | `0.70` |
| **Total** | **End-to-end (deterministic template)** | **`3110.85`** |

*(Individual SQL step executions: `step_1` `262.01ms`, `step_2` `447.32ms`, `step_3` `316.98ms`; `retry_count = 0`, `gemini_calls = 0`.)*

### Additional Scenarios
- **Scenario A (Simple Query):** `"What is the total merchandise revenue?"` -> `completed` (`6,632.53ms`, lightweight 1-step path via live Gemini `gemini-3.5-flash-lite`; compare with Phase 1 simple-query average of `~7.78s`).
- **Scenario B (Ambiguous Metric):** `"Show our revenue performance."` -> `needs_clarification` -> resolved to `completed` upon clarification submission.
- **Scenario C (Unsupported Metric):** `"What is the net profit margin?"` -> `denied` (explicitly reports missing COGS/operating expense data without inventing metrics).
- **Scenario D (Multi-Step Category Analysis):** `"Compare merchandise revenue by product category across two complete historical quarters..."` -> `completed` (`1,718.76ms`).
- **Scenarios E–I (Deterministic Suite):** Transient `503` retry & transparent fallback (`test_scenario_e_transient_503_transparent_fallback`), dependency failure stopping dependent steps (`test_flagship_investigation_and_scenarios_sqlite`), cancellation token (`test_flagship_investigation_and_scenarios_sqlite`), unsafe join rejection (`test_cardinality_aware_sql_validator_blocks_unsafe_joins`), and zero-denominator protection (`test_scenario_i_zero_denominator_and_contribution_reconciliation`) all passed.

---

## 3. Frontend Production Build & Playwright Verification

- **Production Build (`npm run build`):** Succeeded in `6.28s` (`dist/assets/index-D7A17le4.js`, `756.92 kB`). Note: Vite >500 kB bundle chunk-size warning remains.
- **Playwright Live UI Verification (`1920x1080`, `deviceScaleFactor: 2`):**
  - Executed the Flagship Investigation from `Autonomous Research` against live FastAPI + PostgreSQL 16.8.
  - Verified `0` browser `console` errors and `0` `pageerror` exceptions.
  - Verified `2018-Q1`, `2018-Q2`, `SP`, and `Reconciled` rendered in the UI.
  - Opened `EvidenceDrawer` and verified metric, version, source cell, applied filters, and executed SQL.
  - Verified live browser downloads: `aurora_investigation_run_56054ef0978d.csv` and `aurora_investigation_run_56054ef0978d.pdf`.
  - Captured genuine screenshots:
    - `docs/v2/screenshots/investigation_workspace.png`
    - `docs/v2/screenshots/evidence_drawer.png`
