# AURORA V2 — Phase 4 Evaluation Errata & Integrity Audit

Original Phase 4 benchmark artifacts (`docs/v2/evaluation/aurora_eval_v1_dev.jsonl`, `aurora_eval_v1_heldout.jsonl`, `aurora_eval_v1_development_results.json`, `aurora_eval_v1_held_out_results.json`) are **preserved unmodified**. This errata documents findings from the Phase 5 pre-release audit:

1. **`correction_recovery_rate` Denominator/Outcome Bug (`eval_D09`):**
   - Phase 4 reported `correction_recovery_fraction = "1/1"` (`100%`) because `runner.py` checked `corr_attempted and status == "completed"` rather than `corr_attempted and passed`.
   - In `eval_D09`, self-correction fixed the SQL syntax (`QUARTER()` -> `EXTRACT`), so SQL executed (`status="completed"`), but the numerical output (`236,399.51` without `order_status` / date alignment) did not match reference (`236,944.50`). True business-correct recovery rate on Phase 4 held-out was **`0/1` (`0.0%`)**. Fixed in `runner.py`.
2. **`evidence_coverage=1.0` vs `unsupported_claim_rate=0.4783`:**
   - `evidence_coverage` and `evidence_correctness` (`100%`) evaluated the **published** `verified_findings` list (after `validate_numerical_claim` filtered out unverified claims).
   - `unsupported_claim_rate` (`0.4783`) evaluated `rejected_claims / (verified_findings + rejected_claims)`, measuring candidate LLM sentences rejected *before* publication. Both metrics are accurate for their respective denominators, and are now labeled explicitly.
3. **Fallback Correctness (`0/2` on `eval_C06`, `eval_E06`):**
   - `sql_agent` matched the keyword `"freight"` to a generic per-state freight query rather than verifying time-window and grain compatibility. Hardened in Phase 5 to fail safely (`sql_source="none"`) when no exact metric+grain+window fallback exists.
4. **V1 vs V2 Comparison Engine Note:**
   - Both V1 and V2 ran on PostgreSQL 16.8 (`db_backend=postgresql`) for `dev_01`–`dev_05`, representing a system-level comparison on identical data.
5. **Latency Distributions & Cache Separation:**
   - Phase 4 `aurora_eval_v1_*_results.json` cleared `_PROMPT_CACHE` before every case (`clear_cache=True`, cold uncached LLM calls) but combined fast deterministic cases (`G_auth_safety`, `0.03–4ms`) with live Gemini calls (`3,000–10,000ms`). Phase 5 reports separate latencies for answerable vs deterministic cases.
6. **Held-Out Inspection Disclosure:**
   - Because the 17 failures in `aurora_eval_v1_heldout.jsonl` were inspected during Phase 5, `aurora_eval_v1_heldout.jsonl` is now labeled **previously inspected**. A fresh **30-case Release Evaluation Set** (`aurora_eval_v2_release.jsonl`) is used for Phase 5 generalization reporting.
