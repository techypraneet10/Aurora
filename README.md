<div align="center">

<img src="docs/v2/assets/aurora-banner.svg" alt="AURORA — Your data. Understood by AI. Governed Agentic AI Analytics Platform" width="100%" />

<p>
  <a href="#application-showcase">Demo</a> ·
  <a href="#core-capabilities">Features</a> ·
  <a href="#system-architecture">Architecture</a> ·
  <a href="#evaluation-and-engineering-validation">Benchmarks</a> ·
  <a href="#installation-and-quick-start">Installation</a> ·
  <a href="#security-architecture">Security</a>
</p>

<p>
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.12" />
  <img src="https://img.shields.io/badge/FastAPI-0.165.0-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI 0.165.0" />
  <img src="https://img.shields.io/badge/React-19.3-61DAFB?style=flat-square&logo=react&logoColor=101828" alt="React 19" />
  <img src="https://img.shields.io/badge/TypeScript-7.0-3178C6?style=flat-square&logo=typescript&logoColor=white" alt="TypeScript" />
  <img src="https://img.shields.io/badge/PostgreSQL-16.8-4169E1?style=flat-square&logo=postgresql&logoColor=white" alt="PostgreSQL 16.8" />
  <img src="https://img.shields.io/badge/LangGraph-1.2.24-1C3C3C?style=flat-square" alt="LangGraph 1.2.24" />
  <img src="https://img.shields.io/badge/Gemini-3.5_Flash_Lite-4285F4?style=flat-square&logo=googlegemini&logoColor=white" alt="Google Gemini" />
  <img src="https://img.shields.io/badge/MCP-2.3.0_(stdio)-2563EB?style=flat-square" alt="Model Context Protocol 2.3.0" />
  <img src="https://img.shields.io/badge/Docker-Compose-2496ED?style=flat-square&logo=docker&logoColor=white" alt="Docker Compose" />
  <img src="https://img.shields.io/badge/Backend_Tests-105%2F105_Passed-16A34A?style=flat-square" alt="105 of 105 Backend Tests Passed" />
  <img src="https://img.shields.io/badge/Frozen_Eval-99%2F100-2563EB?style=flat-square" alt="Frozen Evaluation 99 of 100" />
</p>

</div>

---

**AURORA — Your data. Understood by AI.**

AURORA (*Autonomous Understanding, Reasoning, Observation and Reliable Analytics*) is a governed agentic AI analytics platform that transforms natural-language business questions into validated SQL queries, multi-step analytical investigations, evidence-backed insights, and interactive reports.

Unlike conventional Text-to-SQL applications, AURORA combines semantic metric definitions, deterministic analytical compilation, LLM-assisted reasoning, independent numerical verification, and secure workspace governance to deliver explainable business intelligence.

---

## Table of Contents

- [Engineering Highlights](#engineering-highlights)
- [Application Showcase](#application-showcase)
- [Problem Statement](#problem-statement)
- [Core Capabilities](#core-capabilities)
- [System Architecture](#system-architecture)
- [Agentic Investigation Workflow](#agentic-investigation-workflow)
- [Real Investigation Example](#real-investigation-example)
- [Technology Stack](#technology-stack)
- [Database and Semantic Layer](#database-and-semantic-layer)
- [Evaluation and Engineering Validation](#evaluation-and-engineering-validation)
- [Security Architecture](#security-architecture)
- [Installation and Quick Start](#installation-and-quick-start)
- [Repository Structure](#repository-structure)
- [Known Limitations and Deployment Status](#known-limitations-and-deployment-status)
- [Project Roadmap](#project-roadmap)
- [Author, License and Acknowledgments](#author-license-and-acknowledgments)

---

## Engineering Highlights

| Metric | Verified Result |
|---|---:|
| Frozen analytical evaluation | **99/100** |
| Answerable benchmark cases | **79/80** |
| Multi-step investigations | **25/25** |
| Clarification handling | **10/10** |
| Safety evaluation | **10/10** |
| Regression evaluation *(previously inspected)* | **50/50** |
| Backend regression tests (`pytest tests/`) | **105/105** |
| PostgreSQL records | **1,550,922** |
| Relational dataset tables | **9** |
| Frozen benchmark P50 latency | **505.81 ms** |
| Frozen benchmark P95 latency | **1,492.78 ms** |

> **Measurement Note:** These are internal, versioned benchmark results on the Olist e-commerce schema, not guarantees of universal accuracy. The single miss in the frozen 100-case evaluation (`79/80` answerable) was caused by an upstream Gemini provider-quota failure. The `50/50` regression suite is tracked separately from unseen evaluation cases.

---

## Application Showcase

<div align="center">
  <img src="docs/v2/screenshots_rebrand/05_executive_overview.png" alt="AURORA Executive Overview Dashboard displaying PostgreSQL 16.8 KPIs, revenue, orders, delivery duration, and review scores" width="100%" />
  <p><em>Executive Overview Dashboard — Live PostgreSQL 16.8 KPIs across 1,550,922 indexed Olist records, top product categories by GMV, and suggested business inquiries.</em></p>
</div>

<table>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/v2/screenshots_auth/01_authentication_gateway.png" alt="AURORA Split-Screen Blue-and-White Authentication Gateway" width="100%" />
      <p align="center"><strong>1. Authentication Gateway</strong><br/>Blue-and-white split-screen portal with Apple, Google, Email Sign-Up, and Log In entry points.</p>
    </td>
    <td width="50%" valign="top">
      <img src="docs/v2/screenshots_rebrand/06_ask_data.png" alt="AURORA Natural-Language Ask Data Interface" width="100%" />
      <p align="center"><strong>2. Ask Data Interface</strong><br/>Natural-language business question bar generating validated SQL, KPIs, and interactive charts.</p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/v2/screenshots_rebrand/07_investigations.png" alt="AURORA Multi-Step Investigation Workspace" width="100%" />
      <p align="center"><strong>3. Multi-Step Investigation Workspace</strong><br/>Bounded step-by-step period comparison, driver decomposition, and reconciliations.</p>
    </td>
    <td width="50%" valign="top">
      <img src="docs/v2/screenshots_rebrand/08_evidence_drawer.png" alt="AURORA Evidence and Provenance Drawer" width="100%" />
      <p align="center"><strong>4. Evidence &amp; Provenance Drawer</strong><br/>Traceable step outputs, metric versions, SQL provenance, and CSV/PDF export actions.</p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/v2/screenshots_rebrand/09_statistical_intelligence.png" alt="AURORA Statistical Intelligence Page" width="100%" />
      <p align="center"><strong>5. Statistical Intelligence</strong><br/>Descriptive statistics, distribution summaries, correlations, and customer/seller segmentation.</p>
    </td>
    <td width="50%" valign="top">
      <img src="docs/v2/screenshots_rebrand/10_dataset_explorer.png" alt="AURORA Dataset Explorer" width="100%" />
      <p align="center"><strong>6. Dataset Explorer</strong><br/>Relational schema browser, column types, record counts, and governed table previews.</p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/v2/screenshots_rebrand/11_governance.png" alt="AURORA Governance and Access Management" width="100%" />
      <p align="center"><strong>7. Governance &amp; Access Management</strong><br/>Workspace RBAC members, dataset permissions, MCP server status, and security audit trail.</p>
    </td>
    <td width="50%" valign="top">
      <img src="docs/v2/screenshots_rebrand/12_ai_performance.png" alt="AURORA System Diagnostics and AI Performance Dashboard" width="100%" />
      <p align="center"><strong>8. System &amp; AI Performance</strong><br/>LLMOps trace latency, token accounting, estimated cost, and evaluation benchmark history.</p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top" align="center">
      <img src="docs/v2/screenshots_auth/02_gateway_mobile.png" alt="AURORA Responsive Mobile Authentication Gateway" width="55%" />
      <p align="center"><strong>9. Mobile Authentication (390×844)</strong><br/>Single-column touch-friendly gateway with zero horizontal overflow.</p>
    </td>
    <td width="50%" valign="top" align="center">
      <img src="docs/v2/screenshots_rebrand/13_mobile_workspace.png" alt="AURORA Responsive Mobile Workspace" width="55%" />
      <p align="center"><strong>10. Mobile Workspace</strong><br/>Collapsible navigation drawer and responsive KPI cards on mobile viewports.</p>
    </td>
  </tr>
</table>

---

## Problem Statement

Traditional business intelligence requires SQL expertise, manual data exploration, and significant analytical effort. Conversely, basic LLM-powered Text-to-SQL prototypes introduce critical engineering and security risks:

- **Incorrect SQL Generation & Hallucinated Metrics:** LLMs invent non-existent columns or conflate merchandise revenue with gross payment volume.
- **Unsafe Joins & Double Counting:** Joining `orders` with `order_items` and `order_payments` in a single flat query silently inflates totals via one-to-many fan-out.
- **Unauthorized Data Access:** Unscoped query execution exposes cross-workspace records or sensitive metadata.
- **Unverifiable & Inconsistent Conclusions:** Free-form narrative summaries fabricate numbers without SQL or step-level provenance.

AURORA resolves these risks by enforcing **catalog-grounded intent contracts**, **deterministic SQL compilation**, **SQLGlot AST + cardinality validation**, **least-privilege read-only execution**, and **independent numerical verification**.

---

## Core Capabilities

### Agentic Analytical Intelligence
- Natural-language business questions with schema-aware analytical planning.
- Typed `AnalyticalIntentIR` validated against Semantic Catalog `v2.0.0`.
- Composable deterministic SQL compilation with Gemini-assisted SQL fallback (`gemini-3.5-flash-lite`).
- Bounded multi-step investigations (up to 4 DB execution steps): temporal comparisons, rankings, and driver contribution analysis.
- Independent `AnalyticalVerifier` checking narrative claims against query outputs.

### Evidence-Grounded Business Intelligence
- Versioned semantic metrics (`v2.0.0`) and approved join relationship definitions.
- Traceable parameterized SQL execution with filter and grain provenance.
- Evidence-linked insights (`EvidenceRecord`), interactive Recharts visualizations, and CSV/PDF report exports.

### Enterprise-Oriented Governance
- Workspace-scoped RBAC (`admin`, `analyst`, `viewer`) across 11 permissions.
- Scoped PostgreSQL Row-Level Security (`investigation_runs`, `analysis_sessions`, `synthetic_tenant_orders`).
- Least-privilege `aurora_analytics` (`REPEATABLE READ READ ONLY`) analytical execution + `aurora_app` metadata role.
- SQLGlot AST validation, row/statement timeout limits, CSRF origin validation, and redacted `SecurityAuditEvent` logging.

### Authentication and Identity
- Email and password authentication with Argon2id hashing and `HttpOnly` JWT session cookies.
- Cryptographically hashed single-use email verification and password recovery tokens (revoking all active sessions on reset) + interactive `reset_password_cli.py`.
- Google OAuth 2.0/OIDC (`PKCE + state + nonce`) and Sign in with Apple (`ES256 + form_post + JWKS`) with `aurora_oauth_binding` browser-session login-CSRF protection *(verified locally with controlled provider fixtures; live external providers require live credentials)*.
- Admin-only workspace invitations (atomic single-use redemption) and controlled zero-membership onboarding.

### AI Interoperability and Observability
- Authenticated local `stdio` Model Context Protocol (MCP) server (`mcp==2.3.0`) exposing `list_datasets`, `describe_schema`, `validate_plan`, and `execute_query`.
- Structured local LLMOps telemetry (stage latency, tokens, estimated cost) with optional Langfuse SDK export.
- Reproducible evaluation harness and workspace-scoped LRU/TTL query caching.

---

## System Architecture

```mermaid
flowchart TD
    UI["React 19 + TypeScript + Vite\n(Nginx Reverse Proxy)"] -->|"JWT + HttpOnly Cookies"| API["FastAPI API Gateway\n(aurora_app metadata role)"]
    MCP_C["MCP Client (local stdio)"] -->|"AURORA_MCP_TOKEN"| MCP_S["MCP Server (mcp 2.3.0)"]
    API --> AUTH["Argon2id + OAuth/OIDC + RBAC + RLS Context"]
    MCP_S --> AUTH
    AUTH --> CACHE["Workspace-Scoped LRU/TTL Cache"]
    CACHE --> LG["LangGraph 7-Node Analytical Orchestration"]
    LG --> CAT["Semantic Catalog v2.0.0 & AnalyticalIntentIR"]
    CAT --> COMP["Deterministic SQL Compiler"]
    CAT --> GEM["Gemini Fallback (gemini-3.5-flash-lite)"]
    COMP --> VAL["SQLGlot AST & Cardinality Validator"]
    GEM --> VAL
    VAL --> PG[("PostgreSQL 16.8\naurora_analytics READ ONLY + App RLS")]
    PG --> STATS["Pandas Statistical Analysis & AnalyticalVerifier"]
    STATS --> REP["Evidence Drawer, Recharts & CSV/PDF Reports"]
    LG --> OBS["Structured Telemetry & Optional Langfuse SDK"]
```

---

## Agentic Investigation Workflow

AURORA executes **nine logical analytical stages** across **seven sequential LangGraph `StateGraph` nodes** (`intent_classifier` → `schema_discovery` → `planner` → `sql_and_execution` [Stages 4–6] → `statistics` → `evidence_insights` → `reporter`):

```mermaid
flowchart LR
    S1["1. Intent Classification\n(AnalyticalIntentIR)"] -->|Ambiguous / Unsafe| CLARIFY["Clarification or\nPolicy Rejection"]
    S1 --> S2["2. Authorized Schema\nDiscovery (Catalog v2.0.0)"]
    S2 --> S3["3. Investigation Planning\n(<= 4 DB Steps)"]
    S3 -->|Supported Pattern| S4A["4a. Deterministic\nSQL Compiler"]
    S3 -->|Fallback Path| S4B["4b. Gemini SQL\nGeneration"]
    S4A --> S5["5. SQLGlot & Cardinality\nValidation"]
    S4B --> S5
    S5 -->|Validation Failure| REJECT["Safe Rejection &\nAudit Log"]
    S5 --> S6["6. Restricted PostgreSQL\nExecution (READ ONLY)"]
    S6 --> S7["7. Pandas Statistical\nAnalysis"]
    S7 --> S8["8. AnalyticalVerifier &\nEvidence Insights"]
    S8 -->|Unverified Claim| WARN["Verification Warning /\nRetry Gate"]
    S8 --> S9["9. Structured Report &\nCSV/PDF Export"]
```

---

## Real Investigation Example

**Question:** *"Compare merchandise revenue across the last two complete calendar quarters and identify the states driving the change."*

1. **Metric & Grain Resolution:** Maps *"merchandise revenue"* to the approved `merchandise_revenue` metric (`SUM(order_items.price)`, distinct from `total_payment_volume`) and resolves the last two complete calendar quarters (`2018-Q1` and `2018-Q2`).
2. **Bounded 3-Step Plan:** Queries quarterly totals, computes quarter-over-quarter delta, and aggregates state-level contributions on `aurora_analytics`.
3. **Verified Reconciliation:**

| Metric | Verified Result |
|---|---:|
| `2018-Q1` Merchandise Revenue | **R$2,777,422.51** |
| `2018-Q2` Merchandise Revenue | **R$2,858,289.74** |
| Revenue Change (`Q2 - Q1`) | **+R$80,867.23** (~**2.91%**) |
| State Contribution Reconciliation Difference | **R$0.00** |

<div align="center">
  <img src="docs/v2/screenshots_rebrand/07_investigations.png" alt="AURORA Flagship Multi-Step Investigation Output for Q1 2018 vs Q2 2018 Revenue Change" width="90%" />
</div>

> **Evidence Provenance Example:** Every numerical claim in the generated report links to a persisted `EvidenceRecord` referencing the `step_id`, executed SQL hash, row count, and exact `Decimal` reconciliation (`sum(state_deltas) == R$80,867.23`, difference `R$0.00`).

---

## Technology Stack

| Layer | Technologies & Verified Versions |
|---|---|
| **Languages** | Python `3.12`, TypeScript `~7.0.2`, SQL |
| **AI Orchestration & LLM** | LangGraph `1.2.24`, Google Gemini (`google-genai==3.6.1`, `gemini-3.5-flash-lite`) |
| **Backend & Validation** | FastAPI `0.165.0`, SQLAlchemy `2.1.9`, Pydantic `2.14.4`, SQLGlot `30.33.0`, Pandas `3.1.1` |
| **Database & Migrations** | PostgreSQL `16.8`, Alembic `1.20.1` (`006_oauth_browser_binding`), SQLite fallback |
| **Frontend** | React `19.3.1`, Vite `8.3.5`, Recharts `3.10.1`, Lucide React `1.65.0` |
| **Interoperability & LLMOps** | Model Context Protocol (`mcp==2.3.0`, `stdio`), Langfuse SDK `3.15.0` |
| **Security** | Argon2id (`argon2-cffi==25.1.0`), `PyJWT==2.15.1`, `google-auth==2.63.1`, OAuth 2.0/OIDC, RBAC, RLS |
| **Infrastructure & Testing** | Docker, Docker Compose, Nginx `1.27`, Pytest `9.2.0`, Playwright, CSV & PDF exports |

---

## Database and Semantic Layer

AURORA indexes **1,550,922 records** across nine relational Olist tables in PostgreSQL `16.8`. One-to-many join inflation (e.g., `orders -> order_items` vs. `orders -> order_payments`) is prevented by semantic catalog grain rules and SQLGlot cardinality checks.

| Table | Records |
|---|---:|
| `orders` | 99,441 |
| `order_items` | 112,650 |
| `customers` | 99,441 |
| `order_payments` | 103,886 |
| `order_reviews` | 99,224 |
| `products` | 32,951 |
| `sellers` | 3,095 |
| `geolocation` | 1,000,163 |
| `product_category_name_translation` | 71 |
| **Total** | **1,550,922** |

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--|{ ORDER_ITEMS : contains
    ORDERS ||--o{ ORDER_PAYMENTS : settled_by
    ORDERS ||--o{ ORDER_REVIEWS : reviewed_by
    PRODUCTS ||--o{ ORDER_ITEMS : referenced_in
    SELLERS ||--o{ ORDER_ITEMS : fulfills
    PRODUCT_CATEGORY_NAME_TRANSLATION ||--o{ PRODUCTS : translates
```

- **Dataset Source:** [Olist Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (Kaggle), provided by Olist Store under **Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International (`CC BY-NC-SA 4.0`)**. Raw CSVs are excluded from this repository.

---

## Evaluation and Engineering Validation

<div align="center">
  <img src="docs/v2/assets/aurora-benchmarks.svg" alt="AURORA Evaluation and Engineering Validation Chart" width="100%" />
</div>

- **Frozen 100-Case Benchmark (`99/100`):** Evaluates answerable queries (`79/80`), multi-step investigations (`25/25`), clarification prompts (`10/10`), and safety/authorization boundaries (`10/10`) with independent PostgreSQL reference queries. One answerable case failed due to Gemini provider quota exhaustion.
- **Regression & Metamorphic Suites:** Separate `50/50` inspected regression suite, metamorphic invariance tests (`test_phase7_metamorphic.py`), workspace cache isolation checks, and `105/105` passing backend tests (`pytest tests/`).
- **Responsive Browser Verification:** Playwright verification across 8 desktop, tablet, and mobile viewports (`1920×1080` to `360×800`) confirmed active wheel/touch/keyboard vertical scrolling and zero horizontal overflow.

See [FINAL_100_CASE_EVALUATION_REPORT.md](docs/v2/FINAL_100_CASE_EVALUATION_REPORT.md), [EVALUATION_METHODOLOGY.md](docs/v2/EVALUATION_METHODOLOGY.md), and [BENCHMARK_DATASET_CARD.md](docs/v2/BENCHMARK_DATASET_CARD.md).

---

## Security Architecture

- **Authentication & Session Revocation:** Argon2id password hashing, HS256 JWT `HttpOnly` (`SameSite=Lax`, `Secure` in production) cookies, single-use SHA-256 verification/reset tokens, full `UserSession` revocation on password reset, and `reset_password_cli.py` for private terminal password resets.
- **OAuth Browser Binding:** Google OAuth (`PKCE + state + nonce`) and Apple Sign-In (`form_post + JWKS`) bind the initiating browser via an `HttpOnly` `aurora_oauth_binding` cookie and atomic `UPDATE ... RETURNING` state consumption (`006_oauth_browser_binding`).
- **Workspace RBAC, Scoped RLS & Least-Privilege Roles:** Workspace membership checks, 11-permission RBAC, PostgreSQL RLS on workspace-scoped application tables, `aurora_app` (metadata) vs. `aurora_analytics` (`READ ONLY`), SQLGlot validation, CSRF origin checks, atomic invitation redemption, process-local rate limiting, and `SecurityAuditEvent` logging.
- **Limitations:** AURORA does not claim SOC 2 compliance, penetration-test certification, or production security certification.

See [FINAL_AUTHENTICATION_SECURITY_REPORT.md](docs/v2/FINAL_AUTHENTICATION_SECURITY_REPORT.md) and [SECURITY_THREAT_MODEL.md](docs/v2/SECURITY_THREAT_MODEL.md).

---

## Installation and Quick Start

### Prerequisites
- Python `3.12+`, Node.js `20+` / `22+`, Docker & Docker Compose, and a Google Gemini API key.
- *Security default:* Public self-registration (`AUTH_ALLOW_PUBLIC_REGISTRATION=false`) and self-service workspace creation (`AUTH_ALLOW_SELF_SERVICE_WORKSPACE=false`) are disabled by default.

### 1. Clone, Dataset Acquisition & Environment
```bash
git clone https://github.com/techypraneet10/AURORA.git
cd AURORA
cp .env.example .env
cp backend/.env.example backend/.env
```
Download the [Olist dataset from Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) and extract the CSVs into `backend/data/olist/`. Configure `POSTGRES_*`, `AUTH_SECRET_KEY` (32+ chars), and `GEMINI_API_KEY` in `backend/.env`.

### 2. Local Setup (Windows PowerShell / Linux & macOS)

<details>
<summary><strong>Windows PowerShell</strong></summary>

```powershell
docker compose up -d postgres --wait
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-lock.txt
alembic upgrade head
python scripts\harden_postgres_roles.py
python scripts\migrate_sqlite_to_postgres.py
python scripts\reconcile_sqlite_postgres.py

# Provision initial administrator interactively (private getpass prompt)
python -m app.security.provisioning --email admin@aurora.local --name "Workspace Admin" --workspace-slug aurora-primary --workspace-name "AURORA Primary" --role admin

# Start FastAPI (single worker for process-local rate limiting)
uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1

# In a second terminal, start Vite frontend
cd ..\frontend
npm ci
npm run dev
```

</details>

<details>
<summary><strong>Linux / macOS</strong></summary>

```bash
docker compose up -d postgres --wait
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-lock.txt
alembic upgrade head
python scripts/harden_postgres_roles.py
python scripts/migrate_sqlite_to_postgres.py
python scripts/reconcile_sqlite_postgres.py

python -m app.security.provisioning --email admin@aurora.local --name "Workspace Admin" --workspace-slug aurora-primary --workspace-name "AURORA Primary" --role admin
uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1

# In a second terminal
cd ../frontend && npm ci && npm run dev
```

</details>

### 3. Docker Compose Production-Style Stack & Tests
```bash
# Build and start isolated stack (PostgreSQL + migrate + role_init + FastAPI + Nginx)
docker compose -f docker-compose.prod.yml up -d --build postgres migrate role_init backend frontend

# Optional: ingest & reconcile Olist dataset
docker compose -f docker-compose.prod.yml --profile ingest up ingest

# Run full backend suite & frontend build
backend/.venv/Scripts/python.exe -m pytest tests/ -v   # Linux/macOS: backend/.venv/bin/python -m pytest tests/ -v
cd frontend && npm run build && npm audit --omit=dev
```

---

## Repository Structure

```text
AURORA/
├── .github/workflows/           # CI workflow definition
├── backend/
│   ├── alembic/versions/        # Schema migrations (001_initial_v2 -> 006_oauth_browser_binding)
│   ├── app/
│   │   ├── api/v1/endpoints/    # FastAPI routes (auth, auth_gateway, analytics, investigations, governance, llmops, sql)
│   │   ├── database/            # SQLAlchemy async/sync engines & session context
│   │   ├── mcp/                 # Authenticated local stdio MCP server
│   │   ├── models/              # ORM models (Olist, auth, audit, LLMOps)
│   │   ├── security/            # Argon2id, JWT, OAuth, email tokens, RBAC, provisioning, reset_password_cli
│   │   └── services/            # LangGraph workflow, Semantic Catalog, AnalyticalIntentIR, SQL compiler, verifier
│   ├── scripts/                 # Postgres role hardening, SQLite->Postgres migration & reconciliation
│   ├── Dockerfile               # Non-root Python 3.12 runtime (single-worker uvicorn)
│   └── requirements-lock.txt    # Pinned Python dependency lockfile
├── frontend/
│   ├── src/components/          # AuthSplitLayout, LoginScreen, AuroraLogo, WorkspaceOnboarding, WorkspaceSelector
│   ├── src/pages/               # Dashboard, AskDataPage, AgentWorkflow, AnalyticsPage, DatasetExplorer, Governance, Settings
│   ├── Dockerfile & nginx.conf  # Multi-stage React 19 + Nginx reverse proxy
│   └── package.json             # Frontend dependencies & build scripts
├── docs/v2/                     # Architecture, security, evaluation, setup guides, SVGs & screenshots
├── tests/                       # 105 automated backend, security, MCP, metamorphic & integration tests
├── docker-compose.yml           # Local PostgreSQL development service
└── docker-compose.prod.yml      # Isolated multi-service deployment stack
```

---

## Known Limitations and Deployment Status

- **External Auth & Telemetry (`NOT TESTED` Live):** Live Google OAuth, Sign in with Apple, SMTP transactional email delivery, Langfuse Cloud ingestion, hosted GitHub Actions CI, and AWS HTTPS staging have not been executed against live external endpoints.
- **Gemini Quota Constraints:** Live LLM fallback paths depend on upstream Gemini API quota availability.
- **Rate Limiting:** `InMemoryRateLimiter` is process-local (`uvicorn --workers 1`); multi-worker deployments require a shared counter store.
- **Dependency Advisories:** `orjson==3.13.0` (transitive via `langgraph-sdk`/`langsmith`) is the latest upstream PyPI release and retains 4 previously documented unpatched advisories as a production release blocker; `pip-audit` timed out querying OSV in the local environment (`pip check` and `npm audit --omit=dev` passed).
- **Analytical Scope:** Supports catalog-approved metrics, dimensions, and bounded hybrid investigations; not a universal arbitrary-SQL engine.

> AURORA is **locally verified and portfolio-ready**, not production-certified.

---

## Project Roadmap

- Live external authentication verification (Google OAuth, Sign in with Apple, and SMTP relay).
- Distributed rate limiting (shared Redis/PostgreSQL store for multi-worker scaling).
- Upstream `orjson` dependency remediation when a compatible patched release is published.
- Hosted GitHub Actions CI execution and AWS HTTPS staging deployment.
- Broader semantic catalog coverage across additional business domains.

---

## Author, License and Acknowledgments

- **Author:** Praneet — [@techypraneet10](https://github.com/techypraneet10)
- **Source-Code License:** Proposed **MIT License** ([PROPOSED_MIT_LICENSE_DRAFT.md](docs/v2/PROPOSED_MIT_LICENSE_DRAFT.md)), pending explicit rights-holder approval before placing a root `LICENSE` file.
- **Dataset & Open-Source Acknowledgments:** [Olist Brazilian E-Commerce Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (`CC BY-NC-SA 4.0`, excluded from the proposed MIT code license), FastAPI, PostgreSQL, LangGraph, Google Gemini, SQLGlot, Model Context Protocol, React, Recharts, and Playwright.
