# AURORA V2 — Investigation Plan Specification

## 1. Typed Plan Schema

Defined in `backend/app/investigation/models.py`:

### `ExecutionBudget`
- `max_db_steps: int = 4`
- `max_rows_per_step: int = 500`
- `max_correction_per_step: int = 1`
- `max_total_gemini_calls: int = 8`
- `investigation_deadline_s: float = 90.0`

### `PlanStep`
- `step_id`: unique step identifier (e.g. `step_1`, `step_2`, `step_3`)
- `title`: human-readable step description
- `step_type`: `"eligibility_check" | "period_totals" | "dimension_breakdown" | "single_query" | "custom_sql"`
- `depends_on`: `List[str]` of upstream `step_id`s
- `required_tables`: `List[str]`
- `approved_joins`: `List[str]`
- `expected_grain`: target aggregation grain (e.g. `quarter`, `customer_state`, `product_category_name_english`)
- `expected_columns`: `List[str]`
- `metric_ids`: `List[str]` resolved from Semantic Catalog `v2.0.0`
- `parameters`: `Dict[str, Any]` bound query parameters

### `InvestigationPlan`
- `plan_id`: unique plan identifier
- `objective`: investigation objective string
- `resolved_metrics`: `List[str]`
- `time_windows`: `List[str]`
- `steps`: `List[PlanStep]`
- `budget`: `ExecutionBudget`
- `completion_criteria`: string
- `planner_mode`: `"lightweight_one_step" | "deterministic_template" | "gemini_structured"`

---

## 2. DAG & Budget Validation (`validate_plan`)

Implemented in `backend/app/investigation/planner.py`:
1. **Non-empty steps:** Rejects plans with zero steps.
2. **Budget cap:** Rejects plans where `len(plan.steps) > plan.budget.max_db_steps` or `plan.budget.max_db_steps > 4`.
3. **Metric validation:** Verifies every metric in `resolved_metrics` and `step.metric_ids` exists in `SemanticCatalogService` (`v2.0.0`).
4. **Missing dependency rejection:** Rejects any `dep` in `step.depends_on` that does not match a known `step_id` in `plan.steps`.
5. **Cycle detection:** Runs DFS cycle detection across the step dependency graph; cyclic dependencies raise `PlanValidationError`.

---

## 3. Complete Calendar Quarter Policy (Olist Dataset)

- Olist raw timestamps span `2016-09-04` to `2018-10-17` (inspected against `orders.order_purchase_timestamp`).
- `2018-Q3` contains only `16` orders in `2018-09` (truncated mid-month) and `2018-Q4` contains only `4` orders.
- Therefore, AURORA V2's documented policy defines the **last two complete calendar quarters** as:
  - Previous complete quarter: **`2018-Q1`** (`2018-01-01` to `2018-04-01` exclusive) — `21,208` total orders (`7,269` Jan, `6,728` Feb, `7,211` Mar).
  - Current complete quarter: **`2018-Q2`** (`2018-04-01` to `2018-07-01` exclusive) — `19,979` total orders (`6,939` Apr, `6,873` May, `6,167` Jun).
- Flagship 3-step DAG (`deterministic_template`):
  1. `step_1` (`eligibility_check`): Verify monthly order counts across 2018 to confirm complete calendar quarters.
  2. `step_2` (`period_totals`, depends on `step_1`): Calculate total `merchandise_revenue` and `order_count` for `2018-Q1` and `2018-Q2`.
  3. `step_3` (`dimension_breakdown`, depends on `step_2`): Calculate `merchandise_revenue` by `customer_state` (or `product_category`) for `2018-Q1` and `2018-Q2`.
