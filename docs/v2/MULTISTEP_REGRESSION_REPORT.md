# AURORA — Multi-Step Investigation Regression Report

**Commit Frozen:** `b99c0d7c638deacd49251ad73ed8304e5318bb9b` (`feature/aurora-v2`)  
**Scope:** Task 1 remediation for `p6_21` and `p6_22` (`top_n` contributor mismatch) and multi-step contribution edge cases.

---

## 1. Root Cause of `p6_21` & `p6_22` Mismatch

During Phase 6 regression evaluation (`aurora_eval_v2_phase6_fresh.jsonl`), `p6_21` and `p6_22` both passed SQL execution and financial reconciliation (`2018-Q1: R$ 2,777,422.51`, `2018-Q2: R$ 2,858,289.74`, `delta: R$ +80,867.23`, `reconciliation_delta: R$ 0.00`), yet failed evaluation due to a **two-row versus five-row contributor mismatch**:

1. **Evaluator Defect (`backend/app/evaluation/runner.py`):** Lines 155–169 unconditionally extracted `step_results["step_2"]["records"]` (the 2-row period-total table) for every `D_multistep` case, ignoring `contribution_analysis.top_contributors` when the case's `expected_result_values` expected contributor-level rows (e.g., 5 customer states or 5 product categories).
2. **Requested `top_n` Support (`backend/app/investigation/statistics.py` & `workflow_v2.py`):** `compute_contribution_analysis` previously hardcoded `[:5]` without extracting requested limits (e.g., "top 2", "top 10") or applying a deterministic tie-breaker when absolute changes matched.

---

## 2. Implemented Remediation

- **`backend/app/evaluation/runner.py`:** Updated `D_multistep` extraction so contributor-shaped expectations (`delta`, `absolute_change`, `customer_state`, `cat`, `group`, or `len(exp_rows) > 2`) compare against `contribution_analysis.top_contributors` (`[{"group": ..., "delta": ...}]`), while period-total expectations continue comparing against `step_2`.
- **`backend/app/investigation/statistics.py`:** Added `top_n: int = 5` parameter and deterministic sort key `(-abs(x.absolute_change), x.group)` while keeping `sum_changes_dec` and `reconciliation_delta` computed over **all** groups independently of `top_n`.
- **`backend/app/investigation/workflow_v2.py`:** `stage7_statistics_node` extracts `\btop\s+(\d+)\b` from the question (defaulting to `5`) and passes `top_n` into `run_deterministic_statistics`.

---

## 3. Regression Test Coverage (`tests/test_phase6_closure.py`)

Command: `.\backend\.venv\Scripts\pytest.exe tests/test_phase6_closure.py -v`  
Result: **3 passed, 1 warning in 1.98s**

| Test | Coverage | Result |
|---|---|---|
| `test_multistep_top_n_variants_and_full_reconciliation` | Top 2, Top 5, Top 10, fewer groups than requested (`top_n=10` with 3 groups), independent full reconciliation (`reconciliation_delta == 0.0`) | PASSED |
| `test_multistep_ties_missing_groups_and_zero_overall_change` | Tied contribution values (deterministic alphabetical tie-break), missing/unattributed groups (`UNKNOWN`), positive + negative contributions, zero overall change (`delta == 0.0`) | PASSED |
| `test_p6_21_and_p6_22_regression_pass` | End-to-end PostgreSQL execution of `p6_21` (state contributors) and `p6_22` (category contributors) | PASSED |
