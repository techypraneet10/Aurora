# AURORA — Composable Deterministic Analytical Compiler Architecture

**Module:** `backend/app/semantic/deterministic_compiler.py`  
**Frozen Commit:** `dfe86063f051a940d3c1328b059bea7ecf24ffc0`

---

## 1. Composable Analytical Operators

`compile_deterministic_sql` composes parameterized, dialect-aware (`postgresql` and `sqlite`) SQL from approved Semantic Catalog v2.0.0 definitions:

1. **Temporal Boundary Operator:** Parses `YYYY-QN` (`2017-Q4`), `QN YYYY` (`Q4 2017`), `Month YYYY` (`December 2017`), `YYYY-MM` (`2018-01`), and single `YYYY` (`2017`) into inclusive-start, exclusive-end timestamp parameters (`%(start_ts)s`, `%(end_ts)s`).
2. **Geographic & Category Filter Operator:** Matches 27 Brazilian states (`(BA)`, `in SP`) and all **71** English product categories from `product_category_name_translation` (longest-first with `\b...\b`). Unrecognized `snake_case` category tokens return `None` rather than silently dropping the filter.
3. **Explicit Status & Review Score Operators:** Compiles explicit single-status order counts (`shipped`, `invoiced`, `delivered`, `canceled`, etc.) and explicit review-score comparisons (`score 1 versus score 5`).
4. **Temporal Bucketing Operator (`_compile_grouped_or_trend_sql`):** Compiles monthly (`DATE_TRUNC('month', ...)` / `strftime('%Y-%m', ...)`) and quarterly trends across `merchandise_revenue`, `freight_value`, `gross_payment_volume`, and `total_orders`.
5. **Dimensional Grouping & Ranking Operator:** Compiles `GROUP BY` + `ORDER BY DESC/ASC` + parameterized `LIMIT %(limit_n)s` across `customer_state`, `product_category`, `seller_state`, and `payment_type`.

## 2. Safety Guarantees

- All filter values and `LIMIT` bounds use bound parameters (`%(...)s`).
- Mixed `order_items` + `order_payments` queries are never joined directly (preventing one-to-many inflation).
- Queries outside verified deterministic operators return `None` and route to Gemini + `SQLValidator`.
