# AURORA — Overall Project Report (`v2.0.0-rc.2`)

**Project:** AURORA (*Autonomous Understanding, Reasoning, Observation and Reliable Analytics*)  
**Active Branch:** `feature/aurora-v2`  
**Release Checkpoints:** `v1.0-baseline` (`8f83e23`) -> Phase 1 (`80bcf0e`) -> Phase 2 (`ebdc32d`) -> Phase 3 (`5920598`) -> Phase 4 (`cfd2934`) -> `v2.0.0-rc.1` (`5d19ab5`) -> **`v2.0.0-rc.2` (`e7f63d0`)**  
**Date:** 2026-12-17

---

## 1. Executive Overview

AURORA is an authenticated, workspace-governed, multi-step AI data analytics platform built over the **1,550,922-record Brazilian Olist E-Commerce relational dataset** (`CC BY-NC-SA 4.0`). Starting from a V1 SQLite/FastAPI/React prototype, AURORA V2 evolved across five engineering phases into a PostgreSQL 16.8–backed analytical system with semantic SQL safeguards, workspace RBAC, Row-Level Security (RLS) on application tables, an official `stdio` Model Context Protocol (MCP) server, structured LLMOps telemetry, reproducible AI evaluation suites, and hardened Docker Compose deployment.

---

## 2. Architecture & Investigation Pipeline

```mermaid
flowchart TD
    UI["React 19 + TypeScript (Nginx Proxy, Lazy Routes)"] -->|"JWT + HttpOnly Cookie"| API["FastAPI Backend (aurora_app)"]
    MCP_C["MCP Client (local stdio)"] -->|"AURORA_MCP_TOKEN"| MCP_S["MCPServer (mcp 2.3.0)"]
    API --> AUTH["Argon2id + RBAC + RLS Context + Audit"]
    MCP_S --> AUTH
    AUTH --> LG["7-Node / 9-Stage Sequential LangGraph V2\n(Deterministic Templates + Gemini SQL)"]
    LG --> CAT["Semantic Catalog v2.0.0\n(12 Metrics, 7 Relationships, 8 Terms)"]
    LG --> VAL["SQLGlot + Cardinality + SemanticIntentContract"]
    LG --> PG[("PostgreSQL 16.8\naurora_analytics READ ONLY + App RLS")]
    LG --> OBS["ObservabilityService (Local Telemetry + Langfuse SDK)"]
```

- **LangGraph Workflow (`workflow_v2.py`):** Executes 9 logical investigation stages across **7 sequential `StateGraph` nodes** (`intent_classifier`, `schema_discovery`, `planner`, `sql_and_execution` [Stages 4–6], `statistics`, `evidence_insights`, `reporter`).
- **Planning Strategy (`planner.py`):** Uses **deterministic planning templates** (1-step queries and 3-step quarterly period comparison + contribution DAGs up to 4 DB steps), rather than open-ended autonomous LLM planning.
- **SQL & Semantic Safeguards (`sql_validator.py`, `intent_classifier.py`):** Enforces read-only AST validation, blocks one-to-many join inflation (`order_items` × `order_payments`, `geolocation` fan-out), and enforces `SemanticIntentContract` rules (rejecting unrequested `order_status = 'delivered'` filters, unrequested `seller_state` grouping, and `COUNT(DISTINCT review_id)` deduplication) with bounded self-correction (`MAX_CORRECTION_ATTEMPTS = 1`).
- **Frontend (`frontend/`):** React 19 + TypeScript + Vite + Recharts across 7 lazy-loaded tabs (`Executive Command`, `Ask Data`, `Autonomous Research`, `Statistical Intelligence`, `Olist Dataset Explorer`, `Governance & Audit`, `System & Diagnostics`). Entry JS is `21.93 kB` (`6.70 kB` gzip), largest chunk is `415.07 kB` (`116.21 kB` gzip), with `0` Vite >500 kB chunk warnings.

---

## 3. Data Foundation & Verified Financial Metrics

- **Database Engine:** PostgreSQL 16.8 (Alembic `004_llmops_telemetry`), reconciled against preserved SQLite baseline `backend/aurora.db`.
- **Total Records:** **1,550,922** across 9 Olist tables (`customers`: 99,441; `orders`: 99,441; `order_items`: 112,650; `order_payments`: 103,886; `order_reviews`: 99,224; `products`: 32,951; `sellers`: 3,095; `geolocation`: 1,000,163; `product_category_name_translation`: 71).
- **Verified Baseline Metrics:**
  - Merchandise Revenue: **R$13,591,643.70** | Freight Value: **R$2,251,909.54** | Payment Volume: **R$16,008,872.12**
  - Total Orders: **99,441** | Paid Orders: **99,440** | Avg Order Payment: **R$160.99**
  - Avg Review Score: **4.0864** | Avg Delivery Duration: **12.56 days** | Canceled Orders: **625** (`0.6285%`)
- **Flagship 3-Step Investigation (Q1 2018 vs. Q2 2018):**
  - 2018-Q1: **R$2,777,422.51** -> 2018-Q2: **R$2,858,289.74** (`+R$80,867.23`, `+2.91%`, `R$0.00` reconciliation delta)
  - Top 5 Contributors: `SP` (`+R$105,815.03`), `MG` (`-R$21,649.74`), `PR` (`+R$13,860.64`), `PE` (`-R$8,965.28`), `PA` (`-R$7,803.34`).

---

## 4. Security, Governance & MCP Integration

- **Authentication & RBAC:** Argon2id password hashing, HS256 JWT + `HttpOnly` cookie sessions with server-side revocation (`user_sessions`), CSRF origin protection, login/API rate limiting, and 11-permission workspace RBAC (`admin`, `analyst`, `viewer`).
- **PostgreSQL Least-Privilege Roles:** Runtime backend uses `aurora_app` (`rolsuper=false`, `rolbypassrls=false`) for application metadata and `aurora_analytics` (`READ ONLY`) for analytics queries. `aurora_owner` (cluster OID 10) is restricted to bootstrap/migrations and rejected at runtime in `staging`/`production`.
- **Row-Level Security (RLS):** Enforced on `investigation_runs`, `analysis_sessions`, and `synthetic_tenant_orders` via transaction-local `set_config('app.current_workspace_id', ..., true)`. The 9 Olist business tables are governed by application-level dataset RBAC.
- **MCP Server (`mcp==2.3.0`):** Authenticated local `stdio` server exposing `list_datasets`, `describe_schema`, `validate_plan`, and `execute_query` using `AURORA_MCP_TOKEN` from server environment. Remote HTTP transport is not implemented.

---

## 5. Verification, Evaluation & Container Readiness

- **Backend Regression Suite (`pytest tests/ -v`):** **`74 passed, 0 failed, 0 skipped`** (`173.05s`, 2 third-party deprecation warnings).
- **Frontend Build & Audit:** `npm run build` passed in `6.83s`; `npm audit --omit=dev` reported `0` vulnerabilities.
- **Evaluation Benchmarks (`gemini-3.5-flash-lite`):**
  - Phase 4 Development (`20` cases): `20/20` (`100%`) | Held-out (`60` cases, previously inspected): `43/60` (`71.67%`).
  - Phase 5 Release (`30` fresh cases): `25/30` (`83.33%`), `20/20` SQL validity/execution, `15/20` answerable accuracy, `5/5` clarification, `5/5` auth/safety, `0` provider failures (`$0.005176` estimated cost).
  - Phase 5.1 Targeted Regression on the 5 failed release cases: `3/5` (`rel_10`, `rel_12`, `rel_13`) now match exact reference figures; `2/5` (`rel_16`, `rel_20`) still exhibit non-status timestamp/filter drift.
- **Fresh Isolated Compose Deployment (`aurora-audit-rc2` on `127.0.0.1:18080`):** Verified full lifecycle (`postgres` -> `migrate` -> `role_init` -> `ingest` `1,550,922` rows & `PASS` reconciliation -> Nginx `/health/ready` `200` -> `aurora_app` non-superuser runtime -> flagship query -> CSV/PDF exports -> backend restart recovery -> clean teardown) using Linux `requirements-lock.txt` + `pip check`.
- **Backup & Restore:** `pg_dump -Fc` (`46,690,168` bytes) restored into isolated `aurora_restore_verify` with `1,550,922` rows and exact financial totals.
- **Known Limitations & `NOT TESTED` Items:** Live Langfuse cloud ingestion (`NOT TESTED`), hosted GitHub Actions CI (`NOT TESTED`), AWS staging/ALB/TLS deployment (`NOT TESTED`), `4` unpatched transitive `orjson==3.13.0` advisories (`fix_versions: []`), `58.44 MB` historical Olist CSVs in early Git commits, and pending rights-holder sign-off for root `LICENSE`.

---

## 6. Overall Readiness Summary

| Dimension | Verdict |
|---|---|
| Local Development & Portfolio Demonstration | **PASS** |
| Reproducible Container Deployment (`docker-compose.prod.yml`) | **PASS** |
| GitHub Public Publication | **CONDITIONAL PASS** (pending `LICENSE` sign-off & Git history decision) |
| AWS Staging Provisioning | **CONDITIONAL PASS** (docs & containers ready; live AWS `NOT TESTED`) |
| Public Staging / Live Langfuse / Production | **NOT TESTED / FAIL** (external infra unverified; `orjson` & `2/5` NL2SQL drift open) |
