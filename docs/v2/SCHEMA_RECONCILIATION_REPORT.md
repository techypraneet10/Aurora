# AURORA V2 — Schema Reconciliation Report

**Date:** 2026-12-16  
**Overall Status:** **`PASS`** (via `backend/scripts/reconcile_sqlite_postgres.py`, output saved in `docs/v2/reconciliation_results.json`)

---

## 1. Table, Null, Timestamp & Index Reconciliation

All 9 Olist tables achieved exact parity between `backend/aurora.db` (`?mode=ro`) and `aurora-postgres` (`aurora_analytics` @ `127.0.0.1:5433`):
- **Row Counts:** `9 / 9` exact match (`1,550,922` total rows).
- **Column-Level Null Counts:** `0` discrepancies across all columns.
- **Min/Max Timestamps:** `0` discrepancies across `orders`, `order_items`, and `order_reviews`.
- **Orphan Checks:** `0` orphan customers/items/payments/reviews; `1` unpaid order in `orders` (`orders_without_payment = 1`, Sept 2016).

---

## 2. Exact Decimal Monetary & Business Metric Comparison

| Metric | SQLite Baseline | PostgreSQL 16.8 | Exact / Tolerance Match |
| :--- | ---: | ---: | :---: |
| Total Orders | `99,441` | `99,441` | Exact Match |
| Merchandise Sales (`SUM(order_items.price)`) | `R$ 13,591,643.70` | `R$ 13,591,643.70` | Exact Match |
| Freight Value (`SUM(order_items.freight_value)`) | `R$ 2,251,909.54` | `R$ 2,251,909.54` | Exact Match |
| Payment Volume (`SUM(order_payments.payment_value)`) | `R$ 16,008,872.12` | `R$ 16,008,872.12` | Exact Match |
| Paid Orders | `99,440` | `99,440` | Exact Match |
| Average Order Payment | `R$ 160.99` | `R$ 160.99` | Exact Match |
| Average Review Score | `4.0864` (`99,224` rows) | `4.0864` (`99,224` rows) | Exact Match |
| Average Delivery Duration | `12.56 days` (`96,470` rows) | `12.56 days` (`96,470` rows) | Exact Match |
| Cancellation Rate | `0.6285%` (`625` canceled) | `0.6285%` (`625` canceled) | Exact Match |
| All 13 Reference Queries | `13 / 13` | `13 / 13` | Exact Match |
