# AURORA — Phase 6 Benchmark Integrity Audit

## 1. History of `aurora_eval_v2_phase6_fresh.jsonl`

- **Initial Write (`task-2433`):** `phase6_eval.py` initially froze `40` cases with SHA-256 `dcf5671cdea31298bf87bc3ae22119b5746e1ca5895cb11c995f61789e874770` **before** populating `expected_result_values` from `reference_sql` (causing `p6_01` to fail with `expected 0, got 1`).
- **Reference Population (`task-2464`):** Before any tuning, `phase6_eval.py` executed each answerable case's independently reviewed PostgreSQL `reference_sql` via `sql_executor.execute_query(..., dialect="postgresql")` to populate `expected_result_values`, producing SHA-256 `c8cb5d2c8f61945d4c0f79607933fecf4d8f7f6f5d5462f9ec8f6465e6f20539`.
- **Execution (`task-2464`):** Scored `38/40` (`95.0%`), `28/30` (`93.33%`) answerable, with `p6_21` and `p6_22` failing (`expected 5, got 2`) due to `runner.py` forcing `step_2` (2-row period totals) instead of `contribution_analysis.top_contributors`.
- **Honest Reclassification:** Because `p6_21` and `p6_22` outcomes were inspected and drove the `runner.py` / `statistics.py` / `workflow_v2.py` Task 1 fix, `aurora_eval_v2_phase6_fresh.jsonl` (`c8cb5d2...`) is **reclassified as a regression benchmark** rather than a fresh unseen evaluation.
- **Fresh Unseen Evaluation:** A brand-new `42`-case evaluation set (`aurora_eval_v2_phase6_final_unseen.jsonl`, containing `12` multi-step investigations) is frozen *after* Task 1 code freeze and executed once without post-inspection tuning.
