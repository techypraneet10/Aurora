# AURORA V2 — Release Notes (`v2.0.0-rc.1`)

## Highlights
- **PostgreSQL 16.8 Migration & Reconciliation:** Migrated all 9 Olist tables (`1,550,922` rows) with composite review keys and zero metric discrepancies; SQLite (`backend/aurora.db`) preserved as fallback.
- **Nine-Stage LangGraph V2 & Evidence Provenance:** Bounded DAG investigations (`max_db_steps <= 4`), `Decimal` contribution reconciliation, and inspectable `EvidenceRecord` drawer + CSV/PDF exports.
- **Enterprise Auth, RBAC, RLS & MCP:** Argon2id + HS256 JWT sessions, 11-permission RBAC (`admin`/`analyst`/`viewer`), PostgreSQL RLS, restart recovery, and 4 governed MCP tools (`mcp==2.3.0`).
- **LLMOps & AI Evaluation:** Provider `usage_metadata` token/cost accounting, Langfuse SDK integration (`local_structured` fallback), 80-case dev/held-out + 30-case release benchmarks, and AI Performance UI.
- **Production Hardening:** Startup rejection of insecure defaults, CSRF origin guard, `/api/v1/health/ready`, Nginx reverse proxy, multi-stage Dockerfiles, GitHub Actions CI, and `97.2%` initial JS bundle reduction (`21.93 kB` entry).
