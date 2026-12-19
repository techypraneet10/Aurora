# AURORA V2 — Enterprise Semantic Catalog Specification

**Catalog Version:** `2.0.0`  
**Implementation:** `backend/app/semantic/models.py`, `backend/app/semantic/catalog_data.py`, `backend/app/semantic/catalog_service.py`  
**API Endpoints:** `/api/v1/dataset/catalog`, `/api/v1/dataset/catalog/metrics`, `/api/v1/dataset/catalog/resolve`, `/api/v1/dataset/drift`

---

## 1. Catalog Components

1. **Dataset Registry (`DatasetEntry`)**: `olist_brazilian_ecommerce` v1.0.0, `1,550,922` records, `2016-09-04 to 2018-10-17`, linked to `docs/v2/DATASET_MANIFEST.json`.
2. **Table Registry (`TableEntry`, 9 tables)**: Business descriptions, primary/composite keys, explicit grain (`1 row per order_id`, `1 row per (review_id, order_id)`, etc.), supported joins, access classifications, and data quality notes.
3. **Column Registry (`ColumnEntry`)**: Database types, business meanings, nullability, semantic types (`identifier`, `currency`, `timestamp`, `dimension`, `rating`), units (`BRL`, `days`, `score_1_5`), and sensitivity classifications (`internal`, `pii_pseudonymized`, `public_catalog`).
4. **Relationship Registry (`RelationshipEntry`, 7 relationships)**: Join keys, cardinality (`1:N`, `N:1`), optionality, approved join direction, allowed join types, aggregation grain, and `pre_aggregation_required` flags.
5. **Business Metric Registry (`MetricEntry`, 12 metrics)**:
   - `merchandise_revenue` (`SUM(order_items.price)` — BRL)
   - `freight_value` (`SUM(order_items.freight_value)` — BRL)
   - `gross_payment_volume` (`SUM(order_payments.payment_value)` — BRL)
   - `total_order_count`, `average_order_payment`, `cancellation_rate`, `average_customer_review_score`, `average_delivery_duration`, `revenue_by_product_category`, `revenue_by_customer_state`, `monthly_revenue`, `payment_method_distribution`.
6. **Business Glossary (`GlossaryEntry`, 8 terms)**: Disambiguates `Revenue` / `Sales` (`merchandise_revenue`) vs `GMV` / `Payment volume` (`gross_payment_volume`) vs `Freight`, and flags unsupported concepts (`profit`, `net revenue`, `margin`).
7. **Unsafe Pattern Rules (`UnsafePatternRule`)**:
   - `CARTESIAN_ITEMS_PAYMENTS`: Flags direct simultaneous joins of `order_items` and `order_payments`.
   - `CARTESIAN_GEOLOCATION`: Flags direct joins to `geolocation` without zip-prefix deduplication.

---

## 2. September 2016 INNER JOIN vs LEFT JOIN Resolution

- **Observed Phase 0 Discrepancy (Q4)**:
  - Reference SQL (`LEFT JOIN` pre-aggregated `payments_per_order`) returned **`4` orders** in `2016-09`.
  - Gemini-generated SQL (`INNER JOIN order_payments`) returned **`3` orders** in `2016-09`.
- **Root Cause**: `orders` has `99,441` total orders, while `order_payments` covers `99,440` distinct `order_id`s (`1` order in `2016-09` has no payment record).
- **Catalog Rule (`orders_to_order_payments`)**:
  - `optional = True`
  - Use `LEFT JOIN` from `orders` when counting **all orders** alongside payments; use `INNER JOIN` **only** when the intended population is explicitly **paid orders**.
  - Covered by deterministic regression test `test_september_2016_inner_vs_left_join_regression`.

---

## 3. Limitations of Static AST Validation

SQLGlot AST inspection catches syntactic mutations and direct same-scope `order_items + order_payments` or `geolocation` joins, but **static validation alone cannot guarantee business correctness** (e.g., `INNER JOIN` vs `LEFT JOIN` population intent, or subtle denominator choices). Semantic correctness requires the Semantic Catalog + reference metric reconciliation.
