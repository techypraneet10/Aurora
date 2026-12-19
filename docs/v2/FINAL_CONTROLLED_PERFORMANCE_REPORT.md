# AURORA — Final Controlled Performance Report (Phase 7.1)

**Workload:** Identical 10-query representative Olist workload (`phase6_performance_verify.py`: 9 single-step SQL queries + 1 multi-step flagship investigation) executed against PostgreSQL 16.8 (`127.0.0.1:5433`, `1,550,922` rows).

---

## Controlled Before-vs-After Comparison

| Metric | Phase 6 (`b99c0d7`) | Phase 7.1 (`dfe8606`) | Artifact |
|---|---|---|---|
| Deterministic routing rate | `6 / 10` (**60.0%**) | `7 / 10` (**70.0%**) | `phase6_performance_results.json` vs `phase7_controlled_performance_results.json` |
| Gemini calls avoided | `6` | `7` | `phase7_controlled_performance_results.json` |
| Cold single-step avg latency (9 queries) | `2,200.46 ms` | `303.85 ms` *(2 queries used deterministic fallback on 429)* | Controlled 10-query workload |
| Warm cache single-step avg latency (9 queries) | `0.09 ms` | `0.06 ms` | `SafeQueryCache` |
| Warm cache hit rate | `100.0%` (`9 / 9`) | `100.0%` (`9 / 9`) | `SafeQueryCache` |
| Cross-workspace / TTL / Invalidation checks | `6 / 6` passed | `6 / 6` passed | `SafeQueryCache` |

> **Methodology Note:** Latency improvements are reported separately on this identical 10-query controlled workload rather than comparing across different benchmark datasets.
