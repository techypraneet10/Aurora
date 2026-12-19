# AURORA V2 — PostgreSQL Security & Hardening Report

## 1. Role Architecture (`backend/scripts/harden_postgres_roles.py`)

| Role | Superuser | CreateRole | CreateDB | BypassRLS | Purpose |
|---|:---:|:---:|:---:|:---:|---|
| `aurora_analytics` | `False` | `False` | `False` | `False` | Read-only SQL execution (`SELECT` on 9 Olist tables + `synthetic_tenant_orders`; no access to `users`, `user_sessions`, `security_audit_events`, `validated_plans`) |
| `aurora_app` | `False` | `False` | `False` | `False` | Restricted app metadata DML (`users`, `workspaces`, `investigation_runs`, `security_audit_events`, etc.; **zero write access** to the 9 Olist tables) |
| `aurora_ingestor` | `False` | `False` | `False` | `False` | Controlled dataset ingestion |
| `aurora_migrator` | `False` | `False` | `False` | `False` | Non-superuser schema migration role (`USAGE, CREATE` on `public`) |
| `aurora_bootstrap` | `True` | `True` | `True` | `False` | Dedicated bootstrap role |
| `aurora_owner` | `True` | `True` | `True` | `True` | Initial Docker cluster bootstrap owner (OID 10; PostgreSQL forbids removing `SUPERUSER` from the initial bootstrap user post-init) |

---

## 2. Schema & Transaction Protections
- `REVOKE CREATE ON SCHEMA public FROM PUBLIC;`
- All `aurora_analytics` executions run in explicit `READ ONLY` transactions (`REPEATABLE READ READ ONLY` for snapshot batches) with `statement_timeout = 15000 ms`.
- SQLGlot `SQLValidator` deterministically blocks `SET ROLE`, `SET SESSION AUTHORIZATION`, `COPY`, `pg_read_file`, `pg_ls_dir`, `lo_import`, `lo_export`, `dblink`, `pg_sleep`, `set_config`, `current_setting`, and writable CTEs.

---

## 3. Rollback Procedure
```bash
python backend/scripts/harden_postgres_roles.py --rollback
```
(Uses `aurora_bootstrap` credentials to restore role attributes if needed.)
