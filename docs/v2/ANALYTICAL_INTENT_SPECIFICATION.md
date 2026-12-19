# AURORA — Analytical Intent Intermediate Representation (`AnalyticalIntentIR`)

**Module:** `backend/app/investigation/models.py` & `backend/app/investigation/intent_classifier.py`  
**Frozen Commit:** `dfe86063f051a940d3c1328b059bea7ecf24ffc0`

---

## 1. Typed Pydantic IR Schema

`AnalyticalIntentIR` extends `SemanticIntentContract` into a strongly typed, catalog-validated intermediate representation capturing:
- **Metrics & Operations:** `metric_ids`, `metric_versions`, `aggregation_operations`, `calculation_methods`, `units`, `currency` (`BRL`).
- **Dimensions & Grain:** `dimensions`, `expected_result_grain`, `null_handling` (`COALESCE(dimension, 'Unknown')`).
- **Filters & Boundaries:** `explicit_filters`, `approved_timestamp_column` (`order_purchase_timestamp`), `date_start_inclusive`, `date_end_exclusive`, `comparison_periods`.
- **Ranking & Limits:** `ranking_method` (`value`, `absolute_change`, `share`), `ranking_direction` (`DESC`, `ASC`), `top_n` (`1..500`).
- **Relationships & Pipeline:** `join_relationships`, `requires_reconciliation`, `expected_output_schema`, `operator_pipeline` (`filter`, `temporal_bucket`, `group`, `aggregate`, `contribution_reconcile`, `rank`).
- **Catalog Validation:** `catalog_validated`, `validation_errors`.

## 2. Catalog Enforcement

`build_analytical_intent_ir` validates every resolved metric and join relationship against `semantic_catalog_service.get_catalog()` (`v2.0.0`). Unsupported financial metrics (`ebitda`, `operating margin`, `gross margin`, `contribution margin`, `margin`, `profit`, `roi`, `ltv`, `cac`, `cogs`, `refund`, `churn`) are rejected via `UNSUPPORTED_MARKERS` before SQL generation.
