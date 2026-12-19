# AURORA — LLM Performance & Reliability Optimization Report

## Implemented Optimizations
- **Deterministic Routing (`deterministic_compiler.py`):** Offloads unambiguous scoped/filtered catalog queries (`rel_16`, `rel_20`, state/category/quarter totals) from Gemini to deterministic parameterized SQL (`0` Gemini calls, `0` tokens, `<20 ms` execution).
- **Provider Pacing & Quota Classification (`gemini_client.py`):** Enforces `GEMINI_MIN_REQUEST_INTERVAL_S` (`4.3s`) + `GEMINI_MAX_CONCURRENCY` (`1`), bounded exponential backoff with jitter, and distinguishes daily quota exhaustion (`per_day`/`daily_limit`/`limit: 0`) from transient 429/503 errors.
- **Pricing Transparency (`pricing.py`):** `gemini-3.5-flash-lite` reference rates (`$0.10`/1M input, `$0.40`/1M output, `$0.025`/1M cached, `pricing_date: 2026-12-17`); clearly labeled as estimated API cost, not billed invoice.
- **Langfuse & Local Telemetry:** Local structured telemetry persists spans, retries, fallback usage, and provider-reported tokens; external Langfuse ingestion remains `NOT TESTED` (no live credentials configured).
