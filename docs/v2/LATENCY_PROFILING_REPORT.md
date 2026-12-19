# AURORA — Phase 7 Latency Profiling & Gemini Reliability Report

**Frozen Application Commit:** `f3af7160eaeae5c51b3540057732e948ca627308` (`feature/aurora-v2`)

---

## 1. Primary Causes of Phase 6 Latency (`16.42s` P50 / `49.86s` P95)

1. **Redundant LLM Insight Narration on Deterministic Queries:** Even when `compile_deterministic_sql` compiled SQL with `0` Gemini calls, `stage8_evidence_node` (`evidence.py`) unconditionally called `insight_generator_service.generate_insights()` via Gemini, incurring `4.3s` provider pacing + Gemini request latency + retry backoff on 503/429s.
2. **Daily Quota Exhaustion Retried as Transient:** `gemini_client.py` `PERMANENT_MARKERS` checked `"per_day"` (underscore), missing Google's `GenerateRequestsPerDayPerProjectPerModel-FreeTier` / `"requests per day"` error string and wasting `~4s` per call on 3 doomed retries.

---

## 2. Implemented Optimizations

- **`backend/app/investigation/evidence.py`:** When `first_res.sql_source == "deterministic_compiled"`, `generate_explainable_insights` synthesizes grounded findings directly from the executed records and `Semantic Catalog v2.0.0` metadata (`0` Gemini calls, `rejected_claims = []`, `unsupported_claim_rate = 0.0`).
- **`backend/app/services/gemini_client.py`:** Added `"requestsperday"`, `"requests per day"`, `"per day limit"` to `PERMANENT_MARKERS` so daily quota exhaustion fails fast without retries (`tests/test_phase7_generalization.py::test_phase7_daily_quota_error_is_non_transient` PASSED).

---

## 3. Before vs. After Measured Latency

| Workload | Before (Phase 6) | After (Phase 7) | Notes |
|---|---|---|---|
| 9 previously failed unseen cases (`u6_16..u6_35`) | 4,063–6,740 ms (single-step w/ 429 retries) | **558.88–1,477.86 ms** (`u6_26`: `6,143.88 ms`; `u6_35`: `7.65 ms`) | Zero Gemini calls for deterministic SQL & multi-step templates |
| 50-case `phase7_unseen_50` (47/50 completed, 3 quota-blocked) | N/A (Phase 6 42-case: `P50 = 16,415.81 ms`, `P95 = 49,862.02 ms`) | **P50 = 621.59 ms**, **P95 = 1,803.03 ms**, **mean = 690.90 ms** | Includes `0.02 ms` auth/clarification & `~600–1,400 ms` PostgreSQL deterministic queries; 3 open-ended LLM cases failed fast on 429 |
| Warm `SafeQueryCache` single-step repeats | `2,200.46 ms` cold | **0.09 ms** warm (`100%` hit rate) | Measured in `phase6_performance_results.json` |
