# AURORA — Hybrid Investigation Planner

## Planning Modes (`app/investigation/planner.py`)
1. **`deterministic_template` (Primary):** 3-step DAG (`eligibility_check` -> `period_totals` -> `dimension_breakdown`) for quarterly period comparisons and state/category contribution analyses (`reconciliation_delta == R$0.00`).
2. **`hybrid_multi_metric` (Phase 6.2):** Bounded multi-step DAG (up to `max_db_steps = 4`) when multiple catalog metrics are requested (e.g., `merchandise_revenue` + `gross_payment_volume`), executing each metric independently at its approved grain to eliminate one-to-many join inflation.
3. **`lightweight_one_step`:** Single validated read-only query for direct aggregations, rankings, trends, and statistical queries.

All plans are validated via `validate_plan_dag()` (cycle detection, missing dependency rejection, budget enforcement `<= 4` DB steps, and Semantic Catalog metric verification).
