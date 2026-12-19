# AURORA — Evidence & Numerical Verification Report

## 1. Deterministic Integrity Verification (`app/investigation/evidence.py`)
Added `verify_report_numerical_integrity(report)` using `Decimal` arithmetic:
- Verifies every `EvidenceRecord` references an executed `step_id` in `step_results`.
- Verifies `contribution_analysis`: `Decimal(current_total) - Decimal(previous_total) == Decimal(overall_change)` (`<= 0.02` rounding tolerance) and `reconciled == True` only when `abs(reconciliation_delta) <= 0.01`.
- Verifies chart series data values reconcile with `top_contributors`.

## 2. Investigation of "7 vs 2" Evidence Count in RC.2
- `run_investigation_v2` generates **7** `EvidenceRecord` entries for the flagship Q1/Q2 2018 investigation (2 period total cells + 5 top state contributor deltas), and `_persist_report` stores all **7** rows in `investigation_evidence`.
- `GET /api/v1/investigations/{run_id}/evidence` returns a JSON object `{"run_id": ..., "evidence_records": [...]}` (2 top-level keys). The RC.2 probe ran `len(ev)` on the response dict (`2` keys) rather than `len(ev["evidence_records"])` (`7` records).
