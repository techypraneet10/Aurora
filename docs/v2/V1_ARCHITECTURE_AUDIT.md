# AURORA V1 Architecture Audit

**Audit Date:** 2026-12-16  
**Baseline Commit:** `8f83e23999f501b730afe6b3afeebece3ce344c2` (`main`)  
**Baseline Tag:** `v1.0-baseline`  
**V2 Development Branch:** `feature/aurora-v2`

---

## 1. Repository & Stack Overview

AURORA V1 is a monolithic full-stack analytics application:
- **Backend (`backend/`)**: Python 3.12.4, FastAPI, Uvicorn, SQLAlchemy (Async + `aiosqlite`), SQLite 3 (`backend/aurora.db`), LangGraph, `google-genai`, SQLGlot, Pandas, NumPy, Scikit-Learn, ReportLab.
- **Frontend (`frontend/`)**: React 19, TypeScript 5.9, Vite 8.3, Recharts, Lucide React.
- **Containerization**: `docker-compose.yml` defining `aurora-backend` (port `8000`) and `aurora-frontend` (Nginx on port `3000` -> container `80`), sharing `./backend/aurora.db` and `./backend/data`.

---

## 2. Backend Architecture & FastAPI Routes

Entrypoint: `backend/app/main.py` (`create_application()`, `lifespan()`).
- **Startup (`lifespan`)**: Calls `init_db()` to create SQLAlchemy audit/registry tables (`analysis_sessions`, `agent_execution_traces`, `dataset_registry`) and pre-loads `backend/data/olist/sample_orders.csv` (50 rows) into `dataset_service` memory cache.
- **CORS**: Configured via `BACKEND_CORS_ORIGINS` plus regex `^https?://.*\.trycloudflare\.com$`.
- **Exception Handler**: Global `Exception` handler masks stack traces and returns HTTP 500 JSON.

API Router (`backend/app/api/v1/api.py`, mounted at `/api/v1`):
1. `health.py`: `/health`, `/health/ping`
2. `dataset.py` (`/dataset`): `/status`, `/tables`, `/schema`, `/preview/{table}`, `/ingest`
3. `analytics.py` (`/analytics`): `/overview`, `/summary`, `/clusters`
4. `analysis.py` (`/analysis`): `/insights`, `/visualization`, `/export/csv`, `/export/pdf`
5. `agents.py` (`/agents`): `/run`, `/sessions`, `/sessions/{session_id}`
6. `sql.py` (`/sql`): `/ask`, `/validate`, `/suggested-questions`

---

## 3. LangGraph State & 6-Node Workflow

Defined in `backend/app/graph/workflow.py` and `backend/app/agents/state.py`:
- **State (`AuroraAgentState`, `TypedDict(total=False)`)**: Combines primary V1 fields (`user_question`, `schema_context`, `generated_sql`, `query_results`, `columns`, `row_count`, `statistical_analysis`, `ai_insights`, `chart_config`, `final_response`, `errors`, `execution_metadata`) with backward-compatible legacy fields (`query`, `session_id`, `dataset_name`, `plan`, `current_step`, `traces`, etc.).
- **Topology**: Linear sequential DAG without conditional routing edges:
  `START -> planner -> sql_agent -> analyst -> insight_generator -> visualization -> reporter -> END`
- **Node Responsibilities**:
  1. `planner_node`: Loads schema context via `schema_discovery_service` and constructs a 4-step analytical plan.
  2. `sql_agent_node`: Calls `sql_agent.ask()` (Gemini NL2SQL + SQLGlot AST validation + `mode=ro` SQLite execution + up to 2 correction attempts + deterministic fallback).
  3. `analyst_node`: Runs `pandas_analysis_service` (descriptive stats, Pareto concentration, period trends, IQR anomalies).
  4. `insight_generator_node`: Calls `insight_generator_service` (Gemini synthesis of direct answer, insights, implications, follow-ups).
  5. `visualization_node`: Calls `chart_service` to select `bar`, `line`, `area`, `pie`/`donut`, or `kpi`.
  6. `reporter_node`: Assembles `final_response`, Markdown report, and execution latencies; `agents.py` persists `AnalysisSession` and `AgentExecutionTrace` rows.

---

## 4. Gemini Configuration & Model Adapter

Defined in `backend/app/config.py` and `backend/app/services/gemini_client.py`:
- **SDK**: `google-genai` (`client.aio.models.generate_content`).
- **Configured Model**: `gemini-3.5-flash-lite` (in `backend/.env` and `Settings.GEMINI_MODEL` default).
- **Client Management**: Lazy `genai.Client` cached per asyncio event loop (`_loop`).
- **In-Memory Cache**: `_PROMPT_CACHE` keyed by SHA-256 of `model:system_instruction:prompt` with `CACHE_TTL_SECONDS = 3600`.
- **Retry Logic**: `max_retries = 3` with `15.0s` `asyncio.wait_for` timeout, retrying only when error text contains `429`, `resource_exhausted`, `quota`, `timeouterror`, `readtimeout`, `connecttimeout`, or `deadline`.
- **Observed Gap**: HTTP `503 UNAVAILABLE` ("high demand") is **not** classified as `is_transient` in `gemini_client.py`, causing immediate failure on attempt 1 and triggering `sql_agent.find_fallback_sql()`.

---

## 5. SQL Generation, Validation & Execution

- **Schema Context (`schema_service.py`)**: Dynamically inspects SQLite tables via `sqlite_master` and `PRAGMA table_info`, injecting table schemas and Olist domain rules into the Gemini system prompt.
- **SQL Validation (`sql_validator.py`)**: Uses `sqlglot.parse(cleaned_sql, read="sqlite")`. Enforces single statement, forbids `Insert`, `Update`, `Delete`, `Drop`, `Alter`, `Create`, `Command`, `Transaction`, `Commit`, `Rollback`, `Pragma`, `TruncateTable`, `Set`, `Kill`, and regex-blocks `ATTACH/DETACH DATABASE`, `VACUUM`, `REINDEX`. Requires `SELECT` or `WITH ... SELECT`.
- **SQL Execution (`sql_executor.py`)**: Opens SQLite with URI `file:{path}?mode=ro`, `QUERY_TIMEOUT_SECONDS = 15.0`, `DEFAULT_MAX_ROWS = 500`, `ABSOLUTE_MAX_ROWS = 1000`.
- **Self-Correction (`sql_agent.py`)**: `MAX_CORRECTION_ATTEMPTS = 2` (up to 3 total attempts). Falls back to `find_fallback_sql()` keyword templates if Gemini errors out.

---

## 6. Database Schema & Ingestion

- **Storage (`backend/aurora.db`, 179.05 MB)**: Single SQLite database holding both:
  - **9 Olist business tables** (`1,550,922` total rows) ingested by `olist_ingestion.py` / `backend/scripts/run_ingestion.py`.
  - **3 application metadata tables**: `analysis_sessions`, `agent_execution_traces`, `dataset_registry`.
- **Declared Foreign Keys**: `0` SQL-level `FOREIGN KEY` constraints (`PRAGMA foreign_key_list` is empty across all 9 Olist tables); relationships are logical/documented only, though indexes exist on key join columns.

---

## 7. Frontend, Reporting & Tests

- **Frontend (`frontend/src/`)**: Single-page React app using local `useState` tab switching (`dashboard`, `ask-data`, `agents`, `analytics`, `dataset`, `settings`) in `App.tsx` (no URL router). `api.ts` reads `VITE_API_BASE_URL` (default `/api/v1`, set to `http://localhost:8000/api/v1` in `frontend/.env`).
- **Reporting (`report_export_service.py`)**: Generates UTF-8 CSV and ReportLab PDF reports from query results and insights.
- **Test Suite (`tests/`)**: 7 test modules (`35` total tests) covering health, dataset endpoints, SQLGlot validation, `mode=ro` execution, Pandas analytics, chart/export services, and LangGraph benchmark workflows.

---

## 8. Documented V1 Architectural Weaknesses

1. **Single-Engine SQLite Coupling**: `sql_executor.py`, `sql_validator.py` (`read="sqlite"`), `schema_service.py`, and `olist_ingestion.py` are tightly coupled to local SQLite; there is no database adapter abstraction for PostgreSQL or external warehouses.
2. **Co-located Operational & Audit Storage**: Business data (1.55M Olist rows) and application audit logs (`analysis_sessions`, `agent_execution_traces`) live in the same `aurora.db` file.
3. **Missing `503` Retry in `gemini_client.py`**: Transient `503 UNAVAILABLE` responses are not retried, causing unnecessary fallback to static SQL templates.
4. **Silent Template Fallback**: `sql_agent.ask()` does not clearly surface in its return payload whether SQL came from live Gemini or `find_fallback_sql()`, and `find_fallback_sql()` can mask LLM outages during evaluation.
5. **Semantic Join Fragility**: As observed in Baseline Q4, Gemini occasionally generates `INNER JOIN order_payments` instead of `LEFT JOIN` pre-aggregated CTEs, dropping unpaid orders (`99,440` vs `99,441`) or risking subtle metric mismatches without a semantic layer / metric registry.
6. **No Declared Foreign Keys in SQLite**: Schema discovery relies on naming conventions rather than enforced `PRAGMA foreign_key_list` constraints.
7. **Linear LangGraph DAG**: `workflow.py` has no conditional edges (e.g., skipping/short-circuiting downstream nodes on fatal SQL failure or routing toclarification).
8. **Deprecation & Bundle Warnings**: `health.py` line 71 uses deprecated `datetime.utcnow()`; Vite production bundle (`738.30 kB`) exceeds the 500 kB chunk warning threshold; `pytest-asyncio` `asyncio_default_fixture_loop_scope` is unset.
9. **No Authentication / Multi-Tenancy**: All API endpoints are unauthenticated, and query history relies on browser `localStorage` + unauthenticated `/agents/sessions`.

---

## 9. V1 Preservation & Rollback Procedure

- **V1 Commit**: `8f83e23999f501b730afe6b3afeebece3ce344c2` on `main`
- **V1 Local Tag**: `v1.0-baseline`
- **V2 Branch**: `feature/aurora-v2`
- **Untracked Preserved Assets**: `docs/screenshots/*`, `docs/CHAPTER_6_SCREENSHOTS.md`, `docs/AURORA_Chapter_6_Screenshots.pdf` (preserved in working tree, not overwritten).
- **Database Preservation**: `backend/aurora.db` (`179.05 MB`) was inspected strictly via `?mode=ro` and remains untouched.

### Rollback to V1
```bash
git checkout main          # or: git checkout v1.0-baseline
# Restore local untracked backend/.env and backend/aurora.db (untouched)
```
