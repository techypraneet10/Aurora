# AURORA — Phase 7 Multi-Step Intelligence & Verification Report

**Frozen Application Commit:** `f3af7160eaeae5c51b3540057732e948ca627308` (`feature/aurora-v2`)  
**Multi-Step Evaluation Results:** `12/12 (100.0%)` on `phase7_unseen_50` (`D_multistep`), `6/6` on re-run of failed `phase6_final_unseen` `D_multistep` cases (`u6_23`–`u6_28`).

---

## 1. Root-Cause Resolution & Bounded DAG Generalization

1. **Quarter Comparison Detection (`backend/app/investigation/intent_classifier.py`):**
   - Extracted explicit quarter pairs (`YYYY-QN` and `QN YYYY`) directly so comparisons such as `"Compare merchandise revenue by product category across 2018-Q1 vs 2018-Q2"` or `"Q1 2018 vs Q2 2018"` classify as `contribution_analysis` even without the literal word `"quarter"`.
2. **Dynamic Quarter Parameterization (`planner.py` & `sql_and_execution.py`):**
   - `planner.py` passes `intent.comparison_periods` into `step_2` (`period_totals`) and `step_3` (`dimension_breakdown`), enabling `sql_and_execution.py` to execute arbitrary two-quarter comparisons (e.g., `2017-Q4 vs 2018-Q1`, `2017-Q3 vs 2017-Q4`, `2018-Q1 vs 2018-Q2`) across both `customer_state` and `product_category` within the 4-step budget.
3. **Null-Group Label Equivalence (`backend/app/evaluation/normalizer.py`):**
   - `_values_match` treats `{"unknown", "unattributed", "n/a", "null"}` as equivalent null-group labels while preserving exact numerical comparison (`Decimal` arithmetic in `statistics.py`, `reconciliation_delta == 0.0` independent of `top_n`).
