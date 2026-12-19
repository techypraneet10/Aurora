# AURORA V2 — Semantic Validation Specification

## 1. Typed Semantic Intent Contract (`SemanticIntentContract`)

Defined in [models.py](file:///c:/Users/Praneet/OneDrive/Desktop/Documents/Aurora/Aurora/backend/app/investigation/models.py) and derived deterministically in [intent_classifier.py](file:///c:/Users/Praneet/OneDrive/Desktop/Documents/Aurora/Aurora/backend/app/investigation/intent_classifier.py) (`build_semantic_intent_contract`):

- `metric_id` & `metric_version`: Approved Semantic Catalog metric identifier (`2.0.0`).
- `requested_dimensions` & `expected_grain`: Explicit grouping dimensions (`seller_city`, `seller_state`, `customer_city`, `customer_state`, `product_category`, `review_score`, `order_year`, `order_month`, `order_quarter`).
- `required_filters`: Mandatory metric filters (e.g., `order_status = 'delivered'` only for `average_delivery_duration`, `order_status = 'canceled'` only for `cancellation_rate`).
- `explicit_delivered_requested`: `True` only when the user explicitly requests delivered/completed/fulfilled orders.
- `allow_distinct_review_id`: `False` unless the user explicitly asks for distinct/unique reviews (preserving the 789 duplicate `review_id` groups across orders).

## 2. Deterministic AST Validation (`SQLValidator.validate_semantic_contract`)

Implemented in [sql_validator.py](file:///c:/Users/Praneet/OneDrive/Desktop/Documents/Aurora/Aurora/backend/app/services/sql_validator.py) using SQLGlot:

1. **Unrequested `delivered` filter detection:** Rejects `order_status = 'delivered'` / `IN ('delivered')` when `explicit_delivered_requested` is `False` and the resolved metric does not require delivered-only population.
2. **Required metric filter enforcement:** Requires `order_status` predicates for `average_delivery_duration` and `cancellation_rate`.
3. **Unrequested extra grouping dimension detection:** Rejects `seller_state` in `GROUP BY` when `seller_city` was requested without `seller_state` (and likewise for `customer_city` vs `customer_state`).
4. **Incorrect `review_id` deduplication detection:** Rejects `COUNT(DISTINCT review_id)` when `allow_distinct_review_id` is `False`.

## 3. Bounded Correction & Limitations

- When `validate_semantic_contract` rejects a query in [sql_agent.py](file:///c:/Users/Praneet/OneDrive/Desktop/Documents/Aurora/Aurora/backend/app/services/sql_agent.py), the bounded correction loop (`MAX_CORRECTION_ATTEMPTS = 1`) passes the exact semantic error back to Gemini and re-validates the corrected SQL.
- **Static validation limitations:** Does not catch every possible unrequested non-status filter (e.g., `order_delivered_customer_date IS NOT NULL` or `order_approved_at` date column substitution) or arbitrary semantic equivalence across complex CTEs.
