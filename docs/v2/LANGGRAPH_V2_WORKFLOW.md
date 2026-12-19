# AURORA V2 — LangGraph V2 Workflow & State Specification

## 1. Graph Definition

The V2 workflow is compiled as a LangGraph `StateGraph(AuroraInvestigationState)` in `backend/app/investigation/workflow_v2.py` (`aurora_v2_workflow`) and invoked via `run_investigation_v2(...)`.

### Nodes & Edges

| Stage | Node Name | Function | Conditional Routing |
|---|---|---|---|
| 1 | `intent_classifier` | `stage1_intent_node` | `status == "denied"` or `"needs_clarification"` -> `END`; else `semantic_schema_discovery` |
| 2 | `semantic_schema_discovery` | `stage2_schema_node` | -> `investigation_planner` |
| 3 | `investigation_planner` | `stage3_planner_node` | `status == "failed"` -> `END`; else `sql_generation` |
| 4 | `sql_generation` | `stage4_sql_gen_node` | -> `deterministic_validation` |
| 5 | `deterministic_validation` | `stage5_validation_node` | -> `secure_execution` |
| 6 | `secure_execution` | `stage6_execution_node` | `status == "cancelled"` -> `investigation_reporter`; else `deterministic_statistics` |
| 7 | `deterministic_statistics` | `stage7_statistics_node` | -> `evidence_and_insights` |
| 8 | `evidence_and_insights` | `stage8_evidence_node` | -> `investigation_reporter` |
| 9 | `investigation_reporter` | `stage9_reporter_node` | -> `END` |

---

## 2. Typed State Model (`AuroraInvestigationState`)

Defined in `backend/app/investigation/models.py`:

- **Identifiers & Control:** `run_id`, `investigation_id`, `user_question`, `clarification_answers`, `access_context`, `dialect`, `dataset_version`, `catalog_version`, `deadline_monotonic`, `max_rows`, `status`, `cancelled`, `simulate_fail_step_id`.
- **Stage 1–3 Payloads:** `intent` (`IntentClassification`), `schema_discovery` (`SchemaDiscoveryResult`), `plan` (`InvestigationPlan`).
- **Stage 4–6 Payloads:** `step_sql`, `validation_verdicts` (`ValidationVerdict`), `step_results` (`StepExecutionResult`).
- **Stage 7–9 Payloads:** `statistical_findings`, `contribution_analysis` (`ContributionAnalysis`), `evidence_records` (`List[EvidenceRecord]`), `explainable_insights` (`ExplainableInsights`), `chart_configs`, `final_report`.
- **Telemetry:** `stage_telemetry` (`List[StageTelemetry]`), `errors`, `warnings`, `retry_count`, `gemini_calls`.

---

## 3. Run Lifecycle & State Transitions

`RunStatus` enum (`backend/app/investigation/models.py`):
- `accepted` -> `{running, needs_clarification, denied, cancelled, failed}`
- `needs_clarification` -> `{running, cancelled, failed}`
- `running` -> `{completed, partial, denied, failed, cancelled}`
- Terminal states (`completed`, `partial`, `denied`, `failed`, `cancelled`) -> `{}` (no outgoing transitions).

Enforced by `validate_transition(current, target)`.

---

## 4. Stage Responsibilities

1. **Stage 1 (`intent_classifier.py`):** Classifies into 10 intent types (`simple_aggregation`, `ranking`, `trend_analysis`, `period_comparison`, `contribution_analysis`, `statistical_analysis`, `multi_step_investigation`, `ambiguous_request`, `unsupported_request`, `non_analytics_request`). Blocks unsupported metrics (e.g. `profit`, `margin`, `refund`) and requests clarification for ambiguous queries (`last quarter`, `Show our revenue performance.`).
2. **Stage 2 (`schema_discovery.py`):** Pins `dataset_version = "1.0.0"` and `catalog_version = "2.0.0"`, retrieves only relevant tables/metrics/relationships from `SemanticCatalogService`, checks for schema drift, and builds compact prompt context.
3. **Stage 3 (`planner.py`):** Produces an `InvestigationPlan` (`lightweight_one_step`, `deterministic_template`, or `gemini_structured`) and validates DAG acyclicity, dependency existence, metric validity, and `ExecutionBudget`.
4. **Stage 4 & 5 (`sql_and_execution.py` + `sql_validator.py`):** Generates parameterized SQL (`%(param)s` for PostgreSQL, `:param` translated for SQLite) and validates syntax, dialect, single statement, read-only type, allowed tables, system-catalog blocking, cardinality rules, and complexity/shape.
5. **Stage 6 (`sql_and_execution.py` + `sql_executor.py`):** Executes validated steps using `CancellationToken` and `REPEATABLE READ READ ONLY` snapshot batches on PostgreSQL. Skips steps whose dependencies failed (`skipped_dependency`).
6. **Stage 7 (`statistics.py`):** Computes `ContributionAnalysis` using `Decimal` arithmetic (`overall_change`, `sum_of_group_changes`, `reconciliation_delta`, zero-denominator handling) and `PandasAnalysisService.analyze_query_results`.
7. **Stage 8 (`evidence.py`):** Emits `EvidenceRecord` items for KPIs and top contributors, validates numerical claims (`validate_numerical_claim`), and separates verified findings, statistical observations, hypotheses, recommendations, and limitations.
8. **Stage 9 (`reporter.py`):** Assembles charts (`ChartService`), KPI cards, execution completeness (`complete`, `partial`, `truncated`, `empty`, `cancelled`, `failed`), and export metadata.
