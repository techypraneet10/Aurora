# AURORA — Phase 6.0 Semantic Failure Root-Cause Analysis (`rel_16` & `rel_20`)

## 1. Reproduction Evidence

Executed `sql_agent.ask()` live against PostgreSQL 16.8 (`aurora-postgres`) using `SemanticIntentContract`:

### `rel_20`: *"What is the total merchandise revenue in Bahia (BA) in 2018-Q1?"*
- **Reference SQL:** `SELECT ROUND(SUM(oi.price)::numeric, 2) AS rev FROM orders o JOIN customers c ON o.customer_id = c.customer_id JOIN order_items oi ON o.order_id = oi.order_id WHERE c.customer_state = 'BA' AND o.order_purchase_timestamp >= '2018-01-01' AND o.order_purchase_timestamp < '2018-04-01'` -> **R$106,023.70**
- **Generated SQL:**
  ```sql
  SELECT ROUND(SUM(oi.price)::numeric, 2) AS total_merchandise_revenue
  FROM orders o
  JOIN customers c ON o.customer_id = c.customer_id
  JOIN order_items oi ON o.order_id = oi.order_id
  WHERE c.customer_state = 'BA'
    AND o.order_purchase_timestamp >= '2018-01-01 00:00:00'
    AND o.order_purchase_timestamp < '2018-04-01 00:00:00'
    AND o.order_status <> 'canceled'
  ```
- **Actual Result:** **R$105,503.00** (understated by `R$520.70`).
- **Root Cause:** Gemini non-deterministically injected `AND o.order_status <> 'canceled'`! `SQLValidator.validate_semantic_contract()` only inspected `exp.EQ` / `exp.In` for `order_status = 'delivered'`, so `NEQ` (`<>` / `!=`) and `NOT IN` on `order_status` were **not** caught.

### `rel_16`: *"What is the total merchandise revenue and order count for computers_accessories in 2018-Q1?"*
- **Reference Result:** `2032` orders, `R$269,786.21`.
- **Phase 5.1 Result:** `2018` orders, `R$267,645.70` (when Gemini injected `o.order_status <> 'canceled'`); **Phase 6.0 Reproduction:** `2032` orders, `R$269,786.21` (when Gemini omitted `order_status <> 'canceled'`).
- **Root Cause:** Exact same stochastic injection of `o.order_status <> 'canceled'` (not caught by `validate_semantic_contract`), plus lack of deterministic SQL compilation for supported metric + dimension + period + filter combinations.
