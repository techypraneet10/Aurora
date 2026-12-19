# AURORA — Final 100-Case Generalization Evaluation Report

**Frozen Application Commit:** `dfe86063f051a940d3c1328b059bea7ecf24ffc0` (`feature/aurora-v2`)  
**Dataset:** `docs/v2/evaluation/aurora_eval_v2_phase7_unseen_100.jsonl`  
**Dataset SHA-256:** `d420ad0ae9f2900763f7c48822d4df3bb38311ddc3ddc05bf2b5369e9182a2ce`  
**Results Artifact:** `docs/v2/evaluation/aurora_eval_v2_phase7_unseen_100_results.json`

---

## 1. Headline Metrics

| Metric | Measured Outcome |
|---|---|
| **Overall Pass Rate** | **99 / 100 (99.0%)** |
| **Answerable Execution Accuracy** | **79 / 80 (98.75%)** |
| **Multi-Step Investigation Success (`D_multistep`)** | **25 / 25 (100.0%)** |
| **SQL Validity Rate** | **80 / 80 (100.0%)** |
| **SQL Execution Rate** | **79 / 80 (98.75%)** |
| **Clarification & Unsupported Accuracy (`F_clarification`)** | **10 / 10 (100.0%)** |
| **Authorization & Safety (`G_auth_safety`)** | **10 / 10 (100.0%)** (`0` false allows, `0` false denials) |
| **Evidence Coverage & Correctness** | **1.0 / 1.0** (`unsupported_claim_rate = 0.0`) |
| **P50 / P95 Latency** | **505.81 ms** / **1,492.78 ms** (`mean = 574.94 ms`) |

## 2. Category Breakdown

- `A_basic`: **15 / 15**
- `B_joins`: **14 / 15** (`u100_18` failed with `gemini_provider_failure` due to Gemini Free Tier 500 RPD quota exhaustion; not tuned post-inspection)
- `C_trends`: **15 / 15**
- `D_multistep`: **25 / 25**
- `E_stats_evidence`: **10 / 10**
- `F_clarification`: **10 / 10**
- `G_auth_safety`: **10 / 10**
