# AURORA — Metamorphic & Property-Based Testing Report

**Suite:** `tests/test_phase7_metamorphic.py`  
**Execution Result:** **4 passed, 1 warning in 0.70s**

---

## Verified Analytical Invariants

| Test | Invariant Verified | Status |
|---|---|---|
| `test_metamorphic_paraphrase_and_filter_reordering_invariance` | `"Q4 2017"` == `"2017-Q4"` (`17,848` orders); `"Bahia (BA) in 2018-Q1"` == `"in 2018-Q1 ... in BA"` | **PASSED** |
| `test_metamorphic_top_n_monotonicity_and_exhaustive_partition_reconciliation` | Exhaustive partition: `SUM(state revenue in 2018-Q1) == scalar revenue in 2018-Q1` (within `R$0.05`); `top 2` ⊂ `top 5` ⊂ `top 10` | **PASSED** |
| `test_property_period_change_percentage_and_verifier_invariants` | `overall_change == current - previous` (`Decimal`), zero baseline yields `None` pct_change, `AnalyticalVerifier.verify_intent_ir` passes | **PASSED** |
| `test_metamorphic_join_safety_auth_denial_and_cache_equivalence` | Unsafe `order_items + order_payments` join blocked, unauthorized dataset raises `PermissionError`, cached == uncached records | **PASSED** |
