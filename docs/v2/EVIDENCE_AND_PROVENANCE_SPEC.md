# AURORA V2 — Evidence & Provenance Specification

## 1. Evidence Record Schema (`EvidenceRecord`)

Defined in `backend/app/investigation/models.py` and persisted in `investigation_evidence` (`backend/app/models/audit.py`):

| Field | Type | Description |
|---|---|---|
| `evidence_id` | `str` | Unique evidence identifier (e.g., `ev_kpi_step_2_0`, `ev_contrib_0`) |
| `run_id` | `str` | Investigation run ID |
| `step_id` | `str` | Execution step ID (`step_1`, `step_2`, ...) |
| `result_id` | `str` | Step execution result ID |
| `metric_id` | `str` | Semantic Catalog metric ID (e.g., `merchandise_revenue`) |
| `metric_version` | `str` | Metric definition version (`2.0.0`) |
| `dataset_version` | `str` | Pinned dataset version (`1.0.0`) |
| `catalog_version` | `str` | Pinned Semantic Catalog version (`2.0.0`) |
| `source_cell` | `str` | Exact row/column reference (e.g., `row[0].merchandise_revenue`, `group[SP].absolute_change`) |
| `source_value` | `Any` | Exact numeric or string value observed in query/statistical output |
| `applied_filters` | `Dict[str, Any]` | Bound parameters / filters applied |
| `time_period` | `Optional[str]` | Period label (e.g., `2018-Q2`) |
| `comparison_period` | `Optional[str]` | Baseline period label (e.g., `2018-Q1`) |
| `calculation_method` | `str` | SQL / Python Decimal formula description |
| `unit` | `str` | Metric unit (e.g., `BRL`) |
| `sql_statement` | `Optional[str]` | Executed SQL statement for auditability |
| `executed_at` | `str` | UTC ISO-8601 execution timestamp |

---

## 2. Numerical Claim Verification (`validate_numerical_claim`)

Implemented in `backend/app/investigation/evidence.py`:
- Extracts all numbers from a candidate narrative claim.
- Verifies that every material number matches a value present in the ground-truth `allowed_numbers` set (collected from SQL step results, KPI values, and `ContributionAnalysis` totals/changes) within tolerance (`1e-2` or `0.5%` relative).
- Claims containing unsupported or fabricated numbers are rejected and recorded in `ExplainableInsights.rejected_claims` rather than presented as verified findings.

---

## 3. Separation of Fact vs. Hypothesis

`ExplainableInsights` explicitly separates:
1. `verified_findings`: Empirical claims backed by `evidence_ids` and verified against `source_cell` values.
2. `statistical_observations`: Deterministic observations from `PandasAnalysisService` and `ContributionAnalysis` (including reconciliation delta check).
3. `possible_explanations`: Non-causal hypotheses explicitly labeled as hypotheses rather than proven causes.
4. `business_recommendations`: Actionable next steps.
5. `data_limitations`: Coverage boundaries (e.g., `2018-Q3` partial data), truncation warnings, or fallback disclosures.
