# AURORA V2 — PostgreSQL Architecture & Dialect Abstraction

**Status:** Active & Verified (`DB_BACKEND=postgresql` in local `backend/.env`)  
**PostgreSQL Runtime:** `PostgreSQL 16.8` (`postgres:16.8-alpine`, container `aurora-postgres`)  
**Drivers:** `asyncpg>=0.29.0` (async SQLAlchemy pool) + `psycopg[binary]>=3.2.0` (Alembic, `COPY`, read-only `SQLExecutor`)

---

## 1. Host vs Container Networking & Port Conflict Resolution

- **Port Conflict:** Host port `5432` was occupied by an existing `financial-rag-postgres` container.
- **Resolution:**
  - `docker-compose.yml` maps `127.0.0.1:${POSTGRES_PORT:-5433}:5432` on the host so `aurora-postgres` runs on `127.0.0.1:5433` without disturbing `financial-rag-postgres`.
  - Container-to-container networking (`aurora-backend` -> `aurora-postgres`) explicitly sets `POSTGRES_HOST: postgres` and `POSTGRES_PORT: 5432` in `docker-compose.yml` `services.backend.environment` so Compose overrides host values from `backend/.env`.
- **Windows `ProactorEventLoop` Fix:** Python 3.12 on Windows defaults to `ProactorEventLoop`, which is incompatible with `psycopg` async mode. `backend/app/database/session.py` uses `postgresql+asyncpg://` for the async SQLAlchemy engine (`pool_size=5`, `max_overflow=10`, `pool_pre_ping=True`, `timeout=10`, `statement_timeout=15000`), while `psycopg` handles sync `COPY`, Alembic, and read-only `SQLExecutor`.

---

## 2. Role Separation (`backend/docker/postgres/01-init-roles.sh`)

1. `aurora_owner`: Superuser / owner for Alembic migrations (`001_initial_v2`).
2. `aurora_ingestor`: Non-superuser DML role (`SELECT, INSERT, UPDATE, DELETE, TRUNCATE`) for `migrate_sqlite_to_postgres.py`.
3. `aurora_analytics`: Non-superuser read-only role (`SELECT`-only, `statement_timeout=15000`, `default_transaction_read_only=on`). Verified denied on `INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `TRUNCATE`, `CREATE`, and `SET ROLE`.

---

## 3. Rollback to SQLite

To revert to V1 SQLite at any time:
```ini
# In backend/.env
DB_BACKEND=sqlite
```
Restart the FastAPI backend; `backend/aurora.db` (`179.05 MB`) remains untouched.
