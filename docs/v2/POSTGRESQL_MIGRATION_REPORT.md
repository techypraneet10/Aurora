# AURORA V2 — PostgreSQL Migration Report

**Date:** 2026-12-16  
**Status:** COMPLETE (`PASS`)  
**PostgreSQL Runtime:** `PostgreSQL 16.8 on x86_64-pc-linux-musl` (`postgres:16.8-alpine`, container `aurora-postgres`)  
**Host Endpoint:** `127.0.0.1:5433` (Container internal port `5432`; port `5432` preserved for `financial-rag-postgres`)

---

## 1. Alembic Schema Migration (`001_initial_v2`)

Executed `alembic upgrade head` against `aurora_owner@127.0.0.1:5433/aurora`:
- Revision: `001_initial_v2 (head)`
- Created 9 Olist tables + 3 application audit/registry tables + `migration_audit_logs` + `alembic_version` (14 relations total).
- Key schema safeguards:
  - `order_reviews`: Composite PK `(review_id, order_id)` preserving all `99,224` rows (`789` duplicate `review_id` groups).
  - `geolocation`: Surrogate `BIGINT` PK (`id`) + non-unique `ix_geolocation_zip_prefix`.
  - Monetary columns (`price`, `freight_value`, `payment_value`): `NUMERIC(12, 2)` with `>= 0` check constraints.

---

## 2. Role & Permission Verification

Verified via `pg_roles`, `information_schema.role_table_grants`, and live `psql` denial tests (even after `SET default_transaction_read_only = off`):
- `aurora_owner`: Superuser / table owner, runs Alembic migrations.
- `aurora_ingestor`: `NOSUPERUSER NOCREATEDB NOCREATEROLE`, DML-only (`SELECT, INSERT, UPDATE, DELETE, TRUNCATE`) on public tables, cannot alter/own sequences (`TRUNCATE ... RESTART IDENTITY` rejected).
- `aurora_analytics`: `NOSUPERUSER NOCREATEDB NOCREATEROLE`, `SELECT`-only on public tables, `statement_timeout=15000`, `default_transaction_read_only=on`. Confirmed **denied** on `INSERT`, `UPDATE`, `DELETE`, `DROP TABLE`, `ALTER TABLE`, `TRUNCATE TABLE`, `CREATE TABLE`, and `SET ROLE aurora_owner`.

---

## 3. Data Migration Results (`backend/scripts/migrate_sqlite_to_postgres.py`)

- **Source Verification:** SHA-256 checksums verified for all `10` CSV files in `backend/data/olist/` against `docs/v2/DATASET_MANIFEST.json`.
- **SQLite Type Coercion:** Whole-number `float` values in `products` integer columns (caused by Pandas `NaN` during V1 ingestion) were verified to have `0` fractional values and coerced to `int` for PostgreSQL `INTEGER` columns.
- **Total Migrated:** **`1,550,922` rows** in **`36.38s` (`39s` script wall time)**:

| Table | Expected | Migrated | Duration (ms) |
| :--- | ---: | ---: | ---: |
| `product_category_name_translation` | 71 | 71 | 42.6 |
| `customers` | 99,441 | 99,441 | 1,724.9 |
| `sellers` | 3,095 | 3,095 | 36.0 |
| `products` | 32,951 | 32,951 | 472.2 |
| `orders` | 99,441 | 99,441 | 3,494.5 |
| `order_items` | 112,650 | 112,650 | 8,321.4 |
| `order_payments` | 103,886 | 103,886 | 6,696.1 |
| `order_reviews` | 99,224 | 99,224 | 5,645.9 |
| `geolocation` | 1,000,163 | 1,000,163 | 9,926.5 |
| **Total** | **1,550,922** | **1,550,922** | **36,380.1** |

- **Idempotency Verified:** Re-running `migrate_sqlite_to_postgres.py` without `--confirm-truncate` skipped re-ingestion cleanly (`Target PostgreSQL already has 1,550,922 Olist rows`).
- **Duplicate Review IDs:** Confirmed `789` duplicate `review_id` groups preserved in `order_reviews`.
