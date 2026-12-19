# AURORA V2 — Portfolio & Demonstration Guide

## 1. Three-Minute Demonstration Script
1. **Login & Workspace Isolation (0:00–0:30):** Sign in via `LoginScreen` (Argon2id + HS256 JWT + `HttpOnly` cookie), show active workspace & role badge in sidebar.
2. **Executive Command & Dataset Explorer (0:30–1:10):** Show real PostgreSQL 16.8 metrics (`1,550,922` rows across 9 Olist tables) and Semantic Catalog `v2.0.0` (12 metrics, join-inflation guard).
3. **Flagship Multi-Step Investigation (1:10–2:15):** Run *"Compare merchandise revenue across the last two complete calendar quarters..."* in `Autonomous Research`, highlight 9-stage monitor, `2018-Q1` (`R$ 2,777,422.51`) -> `2018-Q2` (`R$ 2,858,289.74`), `Reconciled` (`delta = R$ 0.00`), open `EvidenceDrawer`, and export CSV/PDF.
4. **Governance, MCP & AI Performance (2:15–3:00):** Open `Governance & Audit` (MCP `aurora-v2-analytics`, audit events) and `System & Diagnostics` (`AIPerformancePanel` benchmark & trace explorer).

## 2. Seven-Minute Technical Deep-Dive Script
- **Minutes 0–2:** Security boundary & PostgreSQL least-privilege (`aurora_analytics` vs `aurora_app`, RLS fail-closed).
- **Minutes 2–4:** Cardinality-aware SQLGlot validation + 9-stage LangGraph V2 + `Decimal` contribution reconciliation.
- **Minutes 4–5:** Official `mcp==2.3.0` server (`list_datasets`, `describe_schema`, `validate_plan`, `execute_query` with SHA-256 plan binding & TTL).
- **Minutes 5–7:** LLMOps (`local_structured` + `langfuse` SDK), provider `usage_metadata` token accounting, and 80-case evaluation methodology.

## 3. Resume Bullet Points (ATS-Friendly)
- Architected **AURORA V2**, a 9-stage LangGraph + FastAPI + PostgreSQL 16.8 agentic analytics platform over 1.55M e-commerce records with SQLGlot AST validation and `Decimal` financial reconciliation (`0.00` delta).
- Built an enterprise **Semantic Catalog (v2.0.0)** and cardinality-aware SQL validator preventing 1:M Cartesian revenue/payment inflation and `INNER` vs `LEFT JOIN` errors.
- Implemented **Argon2id + JWT** authentication, workspace-scoped RBAC, PostgreSQL Row-Level Security (RLS), and an **official Python MCP server (`mcp==2.3.0`)** with hash-bound plan validation and TTL enforcement.
- Established an **LLMOps evaluation framework** (`ObservabilityService` with Langfuse SDK, provider token/cost accounting, and 80-case dev/held-out + 30-case release benchmarks) and reduced initial frontend bundle payload by **97.2%** (`795.13 kB` -> `21.93 kB`) via `React.lazy` code-splitting.
