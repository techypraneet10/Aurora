# AURORA V2 — Evaluation Methodology

1. **Correctness via Execution, Not SQL String Equality:** `compare_records` normalizes `Decimal`/float precision (`tolerance = 0.05`), column aliases, and row ordering (preserving order when `ordered=True` for top-N/ranking).
2. **Separate Metric Definitions (Exact Numerators/Denominators):**
   - `sql_validity_rate`: valid generated SQL / eligible SQL-generation attempts.
   - `sql_execution_rate`: successfully executed SQL / eligible SQL cases.
   - `execution_accuracy`: exact result match against reviewed PostgreSQL reference SQL / all answerable cases (failures & timeouts remain in denominator).
   - `first_pass_accuracy`: correct without correction or deterministic fallback / answerable cases.
   - `fallback_usage_rate` & `fallback_correctness`: tracked separately.
   - `clarification_accuracy` & `auth_false_allows` / `auth_false_denials`: evaluated separately from answerable SQL cases.
3. **No Tuning on Held-Out:** Development (`20` cases) is used for inspection/experiments; Held-Out (`60` cases) is frozen with SHA-256 checksums before final evaluation.
