# AURORA V2 — AI Performance & Benchmark Evaluation Report

**Benchmark:** `AURORA Olist Internal Analytics Evaluation v1.0`  
**Model:** `gemini-3.5-flash-lite` | **Prompt Version:** `sql_agent_v2.1` | **Database:** PostgreSQL 16.8

---

## 1. Summary Metrics (Exact Numerators & Denominators)

| Metric | Development Split (20 cases) | Held-Out Split (60 cases) |
|---|---:|---:|
| **Overall Cases Passed** | `20/20` (`100.0%`) | `43/60` (`71.67%`) |
| **SQL Validity Rate** | `15/15` (`100.0%`) | `48/48` (`100.0%`) |
| **SQL Execution Success Rate** | `15/15` (`100.0%`) | `46/48` (`95.83%`) |
| **Answerable Execution Accuracy** | `15/15` (`100.0%`) | `34/48` (`70.83%`) |
| **First-Pass Accuracy** | `13/15` (`86.67%`) | `34/48` (`70.83%`) |
| **Correction Recovery Rate** | `0/0` (no corrections needed) | `1/1` (`100.0%`) |
| **Fallback Usage Rate** | `2/15` (`13.33%`, deterministic templates) | `2/48` (`4.17%`, 429 burst fallback) |
| **Fallback Correctness** | `2/2` (`100.0%`) | `0/2` (`0.0%`) |
| **Multi-Step Investigation Success** | `2/2` (`100.0%`) | `6/12` (`50.0%`) |
| **Evidence Coverage / Correctness** | `100.0%` / `100.0%` | `100.0%` / `100.0%` |
| **Unsupported Claim Rate (Rejected)** | `0.3448` | `0.4783` |
| **Clarification Accuracy** | `3/3` (`100.0%`) | `3/6` (`50.0%`) |
| **Auth False Allows / False Denials** | `0` / `0` (`2/2` Category G) | `0` / `0` (`6/6` Category G) |
| **Latency (Mean / P50 / P95)** | `5,091.19` / `4,443.93` / `11,667.01 ms` | `4,769.28` / `4,939.92` / `8,278.03 ms` |
| **Measured Tokens (In / Out / Total)** | `17,505` / `6,496` / `24,001` | `56,505` / `20,537` / `77,042` |
| **Estimated API Cost (USD)** | `$0.004349` | `$0.013865` |

---

## 2. Held-Out Breakdown by Category
- `A_basic`: `11/12`
- `B_joins`: `8/10`
- `C_trends`: `5/8`
- `D_multistep`: `6/12`
- `E_stats_evidence`: `4/6`
- `F_clarification`: `3/6`
- `G_auth_safety`: `6/6`
