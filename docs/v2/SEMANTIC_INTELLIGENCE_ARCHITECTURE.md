# AURORA — Phase 6 Semantic Intelligence Architecture

## 1. Expanded `SemanticIntentContract` (`app/investigation/models.py`)
Captures `metric_id`, `metric_version` (`2.0.0`), `requested_dimensions`, `expected_grain`, `required_filters`, `explicitly_requested_filters`, `explicit_status_filters`, `prohibited_unrequested_filters`, `explicit_delivered_requested`, `allow_distinct_review_id`, `approved_timestamp_column` (`order_purchase_timestamp`), `date_boundary_policy` (`inclusive_start_exclusive_end`), and `currency` (`BRL`).

## 2. Deterministic Catalog-Driven SQL Compiler (`app/semantic/deterministic_compiler.py`)
- Compiles unambiguous scoped/filtered metric queries (`merchandise_revenue`, `freight_value`, `gross_payment_volume`, `total_order_count`) with quarter (`YYYY-QN`), year (`2016–2018`), customer state (`BA`, `SP`, etc.), and product category (`computers_accessories`, etc.) filters directly from Semantic Catalog `v2.0.0` using bound parameters (`%(start_ts)s`, `%(end_ts)s`, `%(state_code)s`, `%(cat_slug)s`).
- Routes unfiltered, ranking, comparison, trend, and complex queries to Gemini + `SQLValidator` (`compile_deterministic_sql` returns `None`).

## 3. Strengthened SQLGlot Semantic Validation (`app/services/sql_validator.py`)
- `validate_semantic_contract()` inspects `exp.Where` across `EQ`, `NEQ` (`<>`/`!=`), `IN`, and `NOT IN` to block unrequested `order_status` filters (the exact root cause of `rel_16` and `rel_20`), unrequested `seller_state`/`customer_state` grouping (`rel_10`), and `COUNT(DISTINCT review_id)` deduplication (`rel_13`).
- Every compiled and Gemini-generated/corrected query passes `SQLValidator.validate()` + `validate_semantic_contract()`.
