# AURORA V2 — Investigation API Reference

All V2 investigation endpoints are mounted under `/api/v1/investigations` (`backend/app/api/v1/endpoints/investigations.py`).
The V1 endpoint `POST /api/v1/agents/run` remains active for backward compatibility.

---

## Endpoints

### 1. `POST /api/v1/investigations`
Create and execute an investigation (synchronously or in background mode).

**Request (`CreateInvestigationRequest`):**
```json
{
  "question": "Compare merchandise revenue across the last two complete calendar quarters available in the Olist dataset. Identify the five customer states that contributed most to the change and explain the findings with supporting evidence.",
  "clarification_answers": {},
  "max_rows": 500,
  "background": false,
  "dialect": null
}
```
- When `background: false`, returns the full investigation report JSON immediately after persisting `InvestigationRun`, `InvestigationStepRecord`, and `InvestigationEvidenceRecord` rows.
- When `background: true`, creates an `asyncio.Task` tracked in `_ACTIVE_TASKS` and returns `{"run_id": "...", "status": "running", "dialect": "..."}`. Note: in-memory `_ACTIVE_TASKS` are cleared on server restart.

---

### 2. `GET /api/v1/investigations?limit=20`
List recent persisted investigation runs ordered by `created_at DESC`.

---

### 3. `GET /api/v1/investigations/{run_id}`
Retrieve current run status, `execution_completeness`, pinned `dataset_version` / `catalog_version`, `total_duration_ms`, and `stage_telemetry`.

---

### 4. `POST /api/v1/investigations/{run_id}/clarify`
Submit clarification answers for an investigation currently in `needs_clarification` status (returns `409 Conflict` for other statuses).

**Request (`ClarifyInvestigationRequest`):**
```json
{
  "clarification_answers": {
    "metric": "merchandise_revenue",
    "time_window": "2018-Q1 vs 2018-Q2"
  }
}
```

---

### 5. `GET /api/v1/investigations/{run_id}/result`
Retrieve the complete persisted investigation report JSON (`original_question`, `direct_answer`, `executive_summary`, `kpi_cards`, `contribution_analysis`, `insights`, `charts`, `evidence_records`, `step_results`, `stage_telemetry`, `export_metadata`).

---

### 6. `GET /api/v1/investigations/{run_id}/plan`
Retrieve the typed `InvestigationPlan` JSON (`plan_id`, `objective`, `resolved_metrics`, `time_windows`, `steps`, `budget`, `planner_mode`).

---

### 7. `GET /api/v1/investigations/{run_id}/steps`
Retrieve all persisted `StepExecutionResult` records for `run_id` (SQL, bound parameters, `sql_source`, `retry_count`, `row_count`, `execution_time_ms`, `records`).

---

### 8. `GET /api/v1/investigations/{run_id}/evidence`
Retrieve all persisted `EvidenceRecord` items for `run_id`.

---

### 9. `POST /api/v1/investigations/{run_id}/cancel`
Cancel a non-terminal investigation run. Validates state transition via `validate_transition(current, RunStatus.CANCELLED)`, triggers `cancel_run_token(run_id)` to abort active DB work, and persists `status = "cancelled"`.

---

### 10. `POST /api/v1/investigations/{run_id}/export/{fmt}`
Export investigation results as `csv` or `pdf`.
- `fmt = "csv"`: returns `text/csv` attachment `aurora_investigation_{run_id}.csv`.
- `fmt = "pdf"`: returns `application/pdf` attachment `aurora_investigation_{run_id}.pdf` containing `run_id`, `dataset_version`, `catalog_version`, `execution_completeness`, SQL, verified findings, recommendations, and tabular records.
