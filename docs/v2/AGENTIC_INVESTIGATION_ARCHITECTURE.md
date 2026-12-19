# AURORA V2 — Agentic Investigation Architecture

## 1. Overview

AURORA V2 upgrades the original six-node V1 Text-to-SQL pipeline into a **bounded, evidence-grounded, nine-stage multi-step business investigation platform** backed by PostgreSQL 16.8 and the Semantic Catalog (`v2.0.0`).

Rather than relying on unconstrained recursive agents, AURORA V2 enforces:
- **Deterministic Intent & Ambiguity Gates** before SQL generation.
- **Catalog-Pinned Schema Discovery** (`dataset_version = 1.0.0`, `catalog_version = 2.0.0`).
- **Directed Acyclic Graph (DAG) Investigation Plans** capped at `max_db_steps = 4`.
- **AST-Level SQL & Cardinality Validation** via SQLGlot and Semantic Catalog rules.
- **Read-Only Snapshot Execution** on PostgreSQL (`aurora_analytics` role, `REPEATABLE READ READ ONLY`, statement timeout, `max_rows + 1` truncation detection, and active cancellation tokens).
- **Deterministic Python/Decimal Statistics** (never delegating financial arithmetic to the LLM).
- **Inspectable Evidence Provenance** linking every material numerical claim to its `run_id`, `step_id`, `result_id`, `metric_id`, and `source_cell`.

---

## 2. Nine-Stage Architecture Diagram

```mermaid
flowchart TD
    U["User / Investigation Workspace"] --> API["FastAPI /api/v1/investigations"]
    API --> S1["Stage 1: Intent Classifier"]
    S1 -->|unsupported_request| DENIED["RunStatus: DENIED"]
    S1 -->|requires_clarification| CLARIFY["RunStatus: NEEDS_CLARIFICATION"]
    S1 -->|valid analytics intent| S2["Stage 2: Semantic Schema Discovery"]

    S2 -->|"Pin dataset v1.0.0 & catalog v2.0.0"| S3["Stage 3: Investigation Planner"]
    S3 -->|"Validate DAG, dependencies, budget <= 4 steps"| S4["Stage 4: PostgreSQL SQL Generation"]
    S4 -->|"Gemini w/ retry OR deterministic template"| S5["Stage 5: Deterministic SQL & Plan Validation"]
    S5 -->|"SQLGlot AST + Cardinality + Complexity"| S6["Stage 6: Secure Multi-Step Execution"]

    S6 -->|"PostgreSQL REPEATABLE READ READ ONLY"| S7["Stage 7: Deterministic Statistical Analysis"]
    S7 -->|"Decimal Contribution + Pandas Analytics"| S8["Stage 8: Evidence & Explainable Insights"]
    S8 -->|"Numeric Claim Verification + Provenance"| S9["Stage 9: Investigation Report Generator"]

    S9 -->|"Persist Run, Steps, Evidence"| DB[("PostgreSQL 16.8\naurora_owner / aurora_analytics")]
    S9 --> OUT["Structured Report + Charts + CSV/PDF Export"]
```

---

## 3. Core Architectural Principles

### 3.1 Bounded Execution & Safety
- **Maximum DB Steps:** `4` steps per investigation (`ExecutionBudget.max_db_steps = 4`).
- **Correction Budget:** At most `1` SQL correction attempt per failed recoverable step (`max_correction_per_step = 1`).
- **Overall Deadline:** Configurable investigation deadline (`90.0s` default) checked across Gemini retries and step loops.
- **Read-Only Analytics Isolation:** Analytics queries execute under the restricted `aurora_analytics` PostgreSQL role inside explicit `READ ONLY` transactions, while run/step/evidence persistence uses the separate `AsyncSessionLocal` metadata session.

### 3.2 Separation of Concerns
| Layer | Responsibility | Implementation |
|---|---|---|
| **Orchestration** | 9-stage LangGraph `StateGraph` | `backend/app/investigation/workflow_v2.py` |
| **Semantic Governance** | Metrics, relationships, glossary, unsafe join rules | `backend/app/services/semantic_catalog.py` |
| **SQL Safety** | AST validation, dialect checks, complexity & shape checks | `backend/app/services/sql_validator.py` |
| **LLM Reliability** | Bounded retries (429/5xx/network), jitter, `Retry-After` | `backend/app/services/gemini_client.py` |
| **Financial Math** | Decimal contribution reconciliation, zero-denominator guards | `backend/app/investigation/statistics.py` |
| **Provenance** | `EvidenceRecord` generation and numeric claim verification | `backend/app/investigation/evidence.py` |
| **Persistence** | `investigation_runs`, `investigation_steps`, `investigation_evidence` | `backend/app/models/audit.py` |
| **UI Workspace** | Composer, 9-stage monitor, KPI/charts, Evidence Drawer | `frontend/src/pages/AgentWorkflow.tsx`, `EvidenceDrawer.tsx` |

### 3.3 Future Phase 3 Compatibility
- `AccessContext` (`principal_id`, `role`, `environment`, `allowed_classifications`, `enforced_auth=False`) is threaded into Stage 2 (`discover_semantic_schema`) and `AuroraInvestigationState` as a server-derived interface for future RBAC/auth enforcement without claiming authentication is currently active.
- V1 `/api/v1/agents/run` remains fully intact for backward compatibility.
