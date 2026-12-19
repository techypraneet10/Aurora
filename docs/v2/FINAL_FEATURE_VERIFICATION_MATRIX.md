# AURORA V2 — Feature Verification Matrix (Updated Phase 5.1)

| Capability | Classification | Evidence |
|---|---|---|
| PostgreSQL 16.8 & 1,550,922 Olist records | **VERIFIED** | Direct SQL queries + fresh `aurora-audit-rc2` ingestion & reconciliation |
| Reference business metrics & flagship Q1/Q2 2018 investigation | **VERIFIED** | `R$13,591,643.70` / `R$16,008,872.12` / `R$0.00` delta; verified via Nginx proxy |
| Least-privilege runtime DB roles (`aurora_app` + `aurora_analytics`) | **VERIFIED** | `SELECT current_user, rolsuper, rolbypassrls` -> `('aurora_app', False, False)` |
| PostgreSQL RLS isolation | **VERIFIED (App Tables)** | Enforced on `investigation_runs`, `analysis_sessions`, `synthetic_tenant_orders` via `set_config`; 9 Olist tables use app-level RBAC |
| 7-node / 9-stage sequential LangGraph workflow | **VERIFIED** | `workflow_v2.py` + deterministic `planner.py` templates (accurately documented) |
| SemanticIntentContract & SQLGlot semantic validation | **PARTIALLY VERIFIED** | 5/5 new unit tests pass; 3/5 previously failed release cases now exact match (`rel_10`, `rel_12`, `rel_13`); 2/5 (`rel_16`, `rel_20`) still drift |
| Argon2id + JWT + Workspace RBAC + CSRF | **VERIFIED** | `test_phase3_security_and_mcp.py`, `test_phase5_release_hardening.py` |
| MCP stdio server (`list_datasets`, `describe_schema`, `validate_plan`, `execute_query`) | **VERIFIED** | Live `stdio_client` session + `test_phase3_security_and_mcp.py` |
| MCP remote HTTP transport | **NOT IMPLEMENTED** | Only local `stdio` supported |
| Fresh isolated production Compose deployment (`aurora-audit-rc2`) | **VERIFIED** | Full lifecycle: `postgres` -> `migrate` -> `role_init` -> `ingest` -> `backend` -> `frontend` -> Nginx -> restart recovery |
| Linux lockfile reproducibility (`requirements-lock.txt`) | **VERIFIED** | Installed cleanly in `python:3.12.4-slim` (`pip check` passed) |
| `orjson==3.13.0` advisories | **PARTIALLY VERIFIED** | 4 transitive CVEs (`fix_versions: []`); documented mitigation & residual risk |
| Live Langfuse ingestion / Hosted CI / AWS staging | **NOT TESTED** | External credentials/infrastructure not provisioned |
