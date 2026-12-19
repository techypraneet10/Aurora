# AURORA V1 Baseline Report

**Generated:** 2026-12-16  
**Branch / Tag:** `feature/aurora-v2` (branched from `main` @ `8f83e23`, tagged `v1.0-baseline`)  
**Gemini Model Configured:** `gemini-3.5-flash-lite` (`is_gemini_configured = True`)

---

## 1. Dataset Verification (`backend/aurora.db`)

Inspected in read-only mode (`?mode=ro`) via `scratch/audit_dataset_and_metrics.py`; full schema, null counts, indexes, and CSV SHA-256 checksums are frozen in `docs/v2/DATASET_MANIFEST.json`.

- **SQLite File Size:** `179.05 MB` (`187,736,064` bytes)
- **Total Olist Records:** `1,550,922` across `9` tables (plus `3` audit tables: `analysis_sessions`, `agent_execution_traces`, `dataset_registry`)
- **Declared Foreign Keys:** `0` across all 9 tables (logical relationships only)

| Table | Rows | Cols | Indexes | Logical Primary Key | Duplicate Key Groups |
| :--- | ---: | ---: | ---: | :--- | :--- |
| `orders` | 99,441 | 8 | 4 | `order_id` | 0 |
| `order_items` | 112,650 | 7 | 3 | `(order_id, order_item_id)` | 0 |
| `order_payments` | 103,886 | 5 | 2 | `(order_id, payment_sequential)` | 0 |
| `order_reviews` | 99,224 | 7 | 3 | `(review_id, order_id)` | 0 *(789 duplicate `review_id` groups across multiple orders)* |
| `products` | 32,951 | 9 | 2 | `product_id` | 0 |
| `customers` | 99,441 | 5 | 3 | `customer_id` | 0 |
| `sellers` | 3,095 | 4 | 2 | `seller_id` | 0 |
| `geolocation` | 1,000,163 | 5 | 2 | *(none)* | — |
| `product_category_name_translation` | 71 | 2 | 1 | `product_category_name` | 0 |

---

## 2. Baseline Business Metrics (Reference SQL)

Executed directly via `docs/v2/reference_sql/run_baseline_metrics.py` using `docs/v2/reference_sql/olist_reference_queries.sql`:

| # | Metric | Reference Value | Notes |
| :---: | :--- | ---: | :--- |
| 1 | **Total Orders** | `99,441` | `COUNT(*)` on `orders` |
| 2 | **Total Merchandise Sales** | `R$ 13,591,643.70` | `SUM(order_items.price)` (excludes freight) |
| 3 | **Total Freight Value** | `R$ 2,251,909.54` | `SUM(order_items.freight_value)` |
| 4 | **Total Payment Value (GMV)** | `R$ 16,008,872.12` | `SUM(order_payments.payment_value)` |
| 5 | **Average Order Payment** | `R$ 160.99` | Across `99,440` paid orders (1 order has no payment row) |
| 6 | **Average Customer Review Score** | `4.0864` | Across `99,224` reviews |
| 7 | **Average Delivery Duration** | `12.56 days` | Across `96,470` delivered orders with timestamps |
| 8 | **Cancellation Rate** | `0.6285%` | `625` canceled / `99,441` total orders |
| 9 | **Top Product Category (Merchandise)** | `health_beauty` (`R$ 1,258,681.34`) | Followed by `watches_gifts` (`R$ 1,205,005.68`), `bed_bath_table` (`R$ 1,036,988.68`) |
| 10 | **Top Customer State (Merchandise)** | `SP` (`R$ 5,202,955.05`) | Followed by `RJ` (`R$ 1,824,092.67`), `MG` (`R$ 1,585,308.03`) |
| 11 | **Monthly Trends Coverage** | `25 months` (`2016-09` to `2018-10`) | Pre-aggregated CTEs for items & payments |
| 12 | **Top Payment Method** | `credit_card` (`78.34%`, `R$ 12,542,084.19`) | Followed by `boleto` (`17.92%`, `R$ 2,869,361.27`) |

### 1:M Cartesian Join Inflation Check
Joining `orders -> order_items -> order_payments` directly without CTE pre-aggregation produces **`117,601` rows** and inflates aggregates:
- **Merchandise Sales:** `R$ 14,209,115.34` vs true `R$ 13,591,643.70` (**`+R$ 617,471.64` inflation**)
- **Payment Value:** `R$ 20,308,134.71` vs true `R$ 16,008,872.12` (**`+R$ 4,299,262.59` inflation**)

---

## 3. Baseline NL2SQL Evaluation (`docs/v2/evaluation/run_baseline_eval.py`)

Evaluated 8 representative natural-language questions against `sql_agent.ask()` (`gemini-3.5-flash-lite`, full results in `docs/v2/evaluation/baseline_eval_results.json`):

| ID | Expected Metric | SQL Valid | Exec OK | Rows | Latency (ms) | Observations |
| :---: | :--- | :---: | :---: | ---: | ---: | :--- |
| **Q1** | `total_orders` | Yes | Yes | 1 | 4,680.48 | Gemini returned `503 UNAVAILABLE`; `gemini_client.py` did not retry 503; served by deterministic fallback SQL (`99,441` orders). |
| **Q2** | `revenue_by_product_category` | Yes | Yes | 10 | 3,871.50 | Exact match (`health_beauty`: `1,258,681.34`). |
| **Q3** | `revenue_by_customer_state` | Yes | Yes | 27 | 7,899.16 | Exact top states (`SP`: `5,202,955.05`, `RJ`: `1,824,092.67`); returned all 27 states (no `LIMIT 10`). |
| **Q4** | `monthly_revenue_trends` | Yes | Yes | 25 | 5,318.43 | Used `INNER JOIN order_payments` instead of `LEFT JOIN` CTE; `2016-09` order count was `3` instead of `4` (dropped unpaid order). |
| **Q5** | `average_customer_review_score` | Yes | Yes | 1 | 1,431.29 | Exact match (`4.0864`). |
| **Q6** | `cancellation_rate` | Yes | Yes | 1 | 1,182.31 | Exact match (`0.6285%`). |
| **Q7** | `payment_method_distribution` | Yes | Yes | 5 | 1,284.91 | Exact match (`credit_card`: `12,542,084.19`). |
| **Q8** | `average_delivery_duration` | Yes | Yes | 1 | 1,331.57 | Exact match (`12.56` days). |

- **Validation Pass Rate:** `8 / 8 (100%)`
- **Execution Success Rate:** `8 / 8 (100%)`

---

## 4. Verification Results (Tests & Build)

- **Backend Test Suite (`backend/.venv/Scripts/pytest.exe tests/ -v`)**:
  - **Result:** `35 passed, 1 warning in 142.82s (0:02:22)`
  - **Warning:** `DeprecationWarning: datetime.datetime.utcnow()` in `backend/app/api/v1/endpoints/health.py:71` + `pytest_asyncio` unset `asyncio_default_fixture_loop_scope`.
- **Frontend Production Build (`cd frontend && npm run build`)**:
  - **Result:** `tsc -b && vite build` succeeded in `2.47s` (`2621` modules transformed).
  - **Warning:** `dist/assets/index-5jIAeu_A.js` is `738.30 kB` (>500 kB minified chunk warning).
