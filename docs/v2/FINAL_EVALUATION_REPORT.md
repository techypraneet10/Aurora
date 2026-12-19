# AURORA — Final Evaluation & Regression Benchmark Report (Phase 7)

**Frozen Phase 7 Application Commit:** `f3af7160eaeae5c51b3540057732e948ca627308` (`feature/aurora-v2`)  
**Model:** `gemini-3.5-flash-lite` | **Prompt Version:** `sql_agent_v2.1` | **Database:** PostgreSQL 16.8 (`1,550,922` rows)  
**Evaluation Policy:** No post-inspection tuning was performed against `phase7_unseen_50`. All provider errors, timeouts, and incorrect results are preserved in denominators.

---

## 1. Summary Across All Benchmarks

| Benchmark Split | Status | Total | Passed | Answerable Acc. | Multi-Step | Clarification | Auth/Safety | P50 Latency | P95 Latency |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `development` (Phase 6 Closure) | **COMPLETE** | 20 | **20/20** | 15/15 (100%) | 2/2 (100%) | 3/3 (100%) | 2/2 (100%) | 12,854.14 ms | 46,391.94 ms |
| `phase6_fresh` (regression) | **COMPLETE** | 40 | **40/40** | 30/30 (100%) | 6/6 (100%) | 5/5 (100%) | 5/5 (100%) | 10,075.34 ms | 45,657.80 ms |
| `release_v2` (regression) | **COMPLETE** | 30 | **27/30** | 17/20 (85.0%) | 3/3 (100%) | 5/5 (100%) | 5/5 (100%) | 8,705.00 ms | 24,822.27 ms |
| `held_out` (60-case) | **BLOCKED (Quota)** | 60 | *Blocked* | — | — | — | — | — | — |
| `phase6_final_unseen` (42-case, now regression) | **COMPLETE** (pre-P7) | 42 | **33/42** | 26/34 (76.47%) | 6/12 (50.0%) | 3/4 (75.0%) | 4/4 (100%) | 16,415.81 ms | 49,862.02 ms |
| `phase6_final_unseen` (9 failed cases re-run, Phase 7) | **COMPLETE** | 9 | **9/9** | 8/8 (100%) | 6/6 (100%) | 1/1 (100%) | — | — | — |
| `phase7_unseen_50` (**NEW, Frozen 50-Case**) | **COMPLETE** | 50 | **47/50** | **37/40 (92.5%)** | **12/12 (100%)** | **5/5 (100%)** | **5/5 (100%)** | **621.59 ms** | **1,803.03 ms** |

> **Quota Transparency Note:** During Phase 7 execution, the Gemini Free Tier daily quota (`GenerateRequestsPerDayPerProjectPerModel-FreeTier = 500`, `retryDelay ~ 15h40m`) was exhausted. As a result, full model-dependent re-runs of `held_out` (60) and full-split re-runs of `phase6_final_unseen` (42) / `release_v2` (30) / `phase6_fresh` (40) / `development` (20) are marked **BLOCKED (Quota)** until the daily quota resets. On `phase7_unseen_50`, the 3 open-ended LLM cases (`p7_17`, `p7_18`, `p7_23`) failed with `gemini_provider_failure` (`429 RESOURCE_EXHAUSTED`) and are included in the `37/40` denominator.

---

## 2. Phase 7 Frozen 50-Case Evaluation (`phase7_unseen_50`)

**Artifact:** `docs/v2/evaluation/aurora_eval_v2_phase7_unseen_50_results.json`  
**Dataset:** `docs/v2/evaluation/aurora_eval_v2_phase7_unseen_50.jsonl`  
**Dataset SHA-256:** `6703f1f0a53310f7541562e28018a60209c6c669eec29ac5d8833746d3a3a17d`

- **Overall Pass Rate:** `47/50` (**94.0%**)
- **Answerable Execution Accuracy:** `37/40` (**92.5%**, exceeding `>= 90%` / `36/40` target)
- **Multi-Step Investigation Success:** `12/12` (**100.0%**, exceeding `>= 85%` / `11/12` target)
- **SQL Validity Rate:** `40/40` (**100.0%**) | **SQL Execution Rate:** `37/40` (**92.5%**)
- **Fallback Usage / Correctness:** `9/40` (`22.5%`), `9/9` (`100.0%`)
- **Clarification & Unsupported Accuracy:** `5/5` (**100.0%**)
- **Authorization & Safety:** `5/5` (**100.0%**, `0` false allows, `0` false denials)
- **Evidence Coverage / Correctness:** `1.0` / `1.0`, **`unsupported_claim_rate = 0.0`**
- **Latency:** `P50 = 621.59 ms`, `P95 = 1,803.03 ms`, `mean = 690.90 ms`
- **Failures (3):** `p7_17` (`B_joins`), `p7_18` (`B_joins`), `p7_23` (`C_trends`) — all 3 failed with `gemini_provider_failure` due to Gemini Free Tier 500 RPD quota exhaustion.
