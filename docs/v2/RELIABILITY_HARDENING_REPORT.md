# AURORA V2 — AI Reliability Hardening Report

## Improvements Implemented
1. **Safe Deterministic Fallback (`sql_agent.py`):** `find_fallback_sql` now rejects fallback matching whenever specific years (`2016–2018`), quarters (`Q1–Q4`), or comparisons (`compare`, `versus`, `vs`) are requested unless an exact matching template exists, and restricts freight-by-state fallback to explicit `"state"` queries.
2. **Gemini Pacing & Quota Distinction (`gemini_client.py`):** Added `GEMINI_MIN_REQUEST_INTERVAL_S` pacing lock and classified daily quota exhaustion (`per_day`, `daily_limit`, `limit: 0`) as non-retryable while preserving bounded exponential backoff + jitter on transient `429`/`503`.
3. **Clarification & Unsupported Coverage (`intent_classifier.py`):** Added `cac`, `customer acquisition cost`, `cogs`, `churn` to `UNSUPPORTED_MARKERS` and broadened ambiguous relative-time (`last year`, `this year`, `recently`) and generic `sales performance` / `net revenue` clarification gates.
4. **Evaluation Errata Fix (`runner.py`):** Fixed `correction_recovery_rate` to require `matched` (exact numerical correctness), not merely SQL execution.
