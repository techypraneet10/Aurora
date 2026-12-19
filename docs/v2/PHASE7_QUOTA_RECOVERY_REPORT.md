# AURORA — Phase 7.1 Gemini Quota Recovery & Retest Report

**Branch:** `feature/aurora-v2` | **Frozen Code Commit:** `dfe86063f051a940d3c1328b059bea7ecf24ffc0`

---

## 1. Gemini Quota Status

- **Model:** `gemini-3.5-flash-lite`
- **Observed Provider Status:** `429 RESOURCE_EXHAUSTED` (`GenerateRequestsPerDayPerProjectPerModel-FreeTier`, limit `500`, `retryDelay: 54813s` / `15h13m33s`).
- **Fail-Fast Behavior Verified:** `gemini_client.py` `PERMANENT_MARKERS` classifies daily quota exhaustion as non-transient (`attempt 1/3`, `0` wasted retries). No billing was enabled and no accounts were rotated.

---

## 2. Retest of `p7_17`, `p7_18`, and `p7_23`

Because commit `dfe8606` added composable deterministic ranking (`GROUP BY` + `ORDER BY` + `LIMIT`) and temporal bucketing (`DATE_TRUNC('month', ...)`), all three cases compiled deterministically with **0 Gemini calls** and matched PostgreSQL 16.8 reference results:

| Case ID | Question | Intent & Source | Comparison Outcome | Latency |
|---|---|---|---|---|
| `p7_17` | `"Which top 5 customer states generated the highest merchandise revenue in 2018-Q2?"` | `ranking` (`deterministic_compiled`) | **PASSED** (`5` rows, `Ordered match`) | `206.03 ms` |
| `p7_18` | `"Which top 5 product categories generated the highest merchandise revenue in 2018-Q1?"` | `ranking` (`deterministic_compiled`) | **PASSED** (`5` rows, `Ordered match`) | `231.18 ms` |
| `p7_23` | `"Show monthly order count trend for 2018-Q1."` | `trend_analysis` (`deterministic_compiled`) | **PASSED** (`3` rows, `Ordered match`) | `294.49 ms` |

- **Original 50-case run (`f3af716`):** `47 / 50` (`3` quota-blocked: `p7_17`, `p7_18`, `p7_23`).
- **Combined recovery / regression outcome (`dfe8606`):** `50 / 50` (reported separately from the original `47/50` run).
