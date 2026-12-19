# AURORA — Final Performance & Cache Verification Report

**Workload:** 10 representative Olist analytics queries (`9` single-step SQL queries + `1` multi-step flagship contribution investigation) executed against PostgreSQL 16.8 (`127.0.0.1:5433`, `1,550,922` rows).  
**Artifact:** `docs/v2/evaluation/phase6_performance_results.json`

---

## 1. Deterministic Routing & Latency Results

| Metric | Measured Value |
|---|---|
| Workload size | 10 queries |
| Deterministic SQL / template routed | 6 / 10 (**60.0%**) |
| Gemini calls avoided | 6 calls |
| Total Gemini calls (cold run) | 3 calls (for non-deterministic queries) |
| Cold single-step average latency (9 queries) | **2,200.46 ms** |
| Warm single-step average latency (9 cached repeats) | **0.09 ms** |
| Warm `SafeQueryCache` hit rate | **100.0%** (9 / 9) |

> **Scope Note:** The 60% deterministic routing rate and latency measurements apply to this 10-query representative workload; open-ended LLM-routed queries remain subject to Gemini API latency (`P50 = 16,415.81 ms`, `P95 = 49,862.02 ms` on the 42-case unseen evaluation).

---

## 2. `SafeQueryCache` Security & Isolation Verification

All six isolation and lifecycle checks passed in `phase6_performance_verify.py`:

- **Cross-workspace cache hit blocked:** `ws-perf-b` did **not** receive a cache hit from `ws-perf-a` (`cross_workspace_cache_hit_blocked = true`).
- **TTL hit before expiration:** `ttl_hit_before_expiry = true`
- **TTL wrong-workspace read blocked:** `ttl_wrong_workspace_blocked = true`
- **TTL expiration enforced:** Entry expired after `1.05s` for `ttl_seconds=1` (`ttl_expired_after_1s = true`).
- **Workspace invalidation:** `invalidate_workspace("ws-1")` removed `1` entry and subsequent read returned `None` (`workspace_invalidation_verified = true`).
