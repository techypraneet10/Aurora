# AURORA — Final 50-Case Benchmark Verification (Regression)

**Classification:** **Regression Verification** (repeated execution on inspected dataset `aurora_eval_v2_phase7_unseen_50.jsonl`)  
**Dataset SHA-256 (LF):** `6703f1f0a53310f7541562e28018a60209c6c669eec29ac5d8833746d3a3a17d`  
**Dataset SHA-256 (Windows CRLF on disk):** `7350B0D69252ED0B54A765A6F6572148C611FD84064D6C5BBE2DDF7812174CD5`  
**Original Baseline Result (Commit `f3af716`):** `47 / 50` (`aurora_eval_v2_phase7_unseen_50_results.json`)  
**Phase 7.1 Regression Result (Commit `dfe8606`):** `50 / 50` (`aurora_eval_v2_phase7_unseen_50_p71_results.json`)

---

| Metric | Measured Result (`dfe8606`) |
|---|---|
| **Overall Success** | **50 / 50 (100.0%)** |
| **Answerable Execution Accuracy** | **40 / 40 (100.0%)** |
| **Multi-Step Success (`D_multistep`)** | **12 / 12 (100.0%)** |
| **Clarification & Unsupported (`F_clarification`)** | **5 / 5 (100.0%)** |
| **Authorization & Safety (`G_auth_safety`)** | **5 / 5 (100.0%)** (`0` false allows, `0` false denials) |
| **SQL Validity & Execution** | **40 / 40 (100.0%)** |
| **Evidence Coverage & Correctness** | **1.0 / 1.0** (`unsupported_claim_rate = 0.0`) |
| **Provider Failures** | **0** |
| **P50 / P95 Latency** | **259.90 ms** / **582.12 ms** (`mean = 272.23 ms`) |
