# AURORA — Multi-Step Generalization Report

**Frozen Commit:** `dfe86063f051a940d3c1328b059bea7ecf24ffc0`  
**Measured Multi-Step Accuracy:** `12/12` (`100%`) on `phase6_final_unseen` regression, `25/25` (`100%`) on `phase7_unseen_100`.

---

## 1. Key Generalizations

- **Natural-Language Quarter Comparison Extraction:** `classify_intent` extracts explicit quarter pairs (`YYYY-QN` and `QN YYYY`) regardless of whether the literal word `"quarter"` appears.
- **Dynamic Quarter Parameterization:** `planner.py` passes `intent.comparison_periods` into `step_2` and `step_3`, and `sql_and_execution.py` executes arbitrary two-quarter comparisons (e.g., `2017-Q2 vs 2017-Q3`, `2017-Q3 vs 2017-Q4`, `2017-Q4 vs 2018-Q1`, `2018-Q1 vs 2018-Q2`) across `customer_state` and `product_category` within the 4-step budget.
- **Full DAG Step Contracts:** Every `PlanStep` declares `objective`, `metric_ids`, `expected_grain`, `expected_columns`, `depends_on`, `time_period`, `calculation_method`, and `completion_criteria`.
- **Top-N & Reconciliation Independence:** `compute_contribution_analysis` reconciles all eligible groups (`reconciliation_delta == 0.0`) independently of `top_n` (`2`, `3`, `5`, `10`, ties, negative deltas, missing groups).
