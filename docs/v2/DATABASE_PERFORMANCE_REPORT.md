# AURORA — PostgreSQL Performance Report (`EXPLAIN ANALYZE BUFFERS`)

Profiled representative workloads directly against PostgreSQL 16.8 (`aurora-postgres`, `1,550,922` rows) as `aurora_analytics`:

| Workload | Plan Summary | Shared Buffer Hits / Reads | Execution Time |
|---|---|---|---|
| `q_2018_q1_ba` (State + Quarter Revenue) | `Bitmap Index Scan` (`ix_orders_purchase_ts`, `ix_customers_state`) + `Index Scan` (`pk_order_items`) | `6,016` hit / `0` read | **17.506 ms** |
| `q_2018_q1_cat` (Category + Quarter Revenue & Orders) | `Bitmap Index Scan` (`ix_products_category_name`) + `Index Scan` (`ix_order_items_product_id`, `orders_pkey`) | `43,498` hit / `0` read | **170.941 ms** |
| `q_flagship_q1_q2` (Q1–Q2 State Aggregation) | `Parallel Hash Join` + `Parallel Seq Scan` (2 workers) + `Finalize GroupAggregate` | `5,363` hit / `317` read | **141.814 ms** |

**Decision:** All representative queries execute in `17.5 ms`–`170.9 ms` using existing indexes (`ix_orders_purchase_ts`, `ix_customers_state`, `ix_products_category_name`, `ix_order_items_product_id`, `pk_order_items`, `orders_pkey`). No additional indexes or materialized views were added to avoid unnecessary write/storage overhead.
