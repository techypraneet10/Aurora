# AURORA V2 — V1 vs V2 Comparison Report

## 1. Evaluation Scope
Compared preserved V1 LangGraph workflow (`aurora_workflow` on PostgreSQL 16.8) against AURORA V2 (`run_investigation_v2` on PostgreSQL 16.8) across **5 mutually supported questions** (`dev_01`–`dev_05`), using identical `gemini-3.5-flash-lite` model settings and frozen Olist data (`1,550,922` rows). Questions unsupported by V1 (multi-step quarterly contribution, clarification gates, RBAC/MCP) are excluded from head-to-head SQL accuracy.

---

## 2. Head-to-Head Results (`phase4_experiments_and_v1_v2.json`)

| Case | Question | V1 Status & Latency | V2 Passed & Latency | V2 Measured Tokens |
|---|---|---|---|---:|
| `dev_01` | Total orders | `success` (`4,656.18 ms`) | `True` (`2,882.53 ms`) | `1,240` |
| `dev_02` | Total merchandise revenue | `success` (`3,548.43 ms`) | `True` (`3,334.51 ms`) | `1,325` |
| `dev_03` | Total freight value | `success` (`3,529.17 ms`) | `True` (`4,164.13 ms`) | `1,336` |
| `dev_04` | Gross payment volume | `success` (`4,373.83 ms`) | `True` (`3,726.59 ms`) | `1,296` |
| `dev_05` | Average review score | `success` (`3,327.23 ms`) | `True` (`4,040.76 ms`) | `1,235` |

- **Mutually Supported Accuracy:** V1 `5/5`, V2 `5/5` (identical exact numerical outputs).
- **Mean Latency (5 cases):** V1 `3,886.97 ms`, V2 `3,629.70 ms`.
- **Architectural Capabilities Only in V2:** Semantic Catalog `v2.0.0`, 9-stage telemetry, deterministic `Decimal` statistics, `EvidenceRecord` provenance, Argon2id/JWT auth, RBAC, PostgreSQL RLS, and MCP `stdio` server.
