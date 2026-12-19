# AURORA — Independent Analytical Verification Report

**Module:** `backend/app/investigation/verifier.py` (`AnalyticalVerifier`)  
**Frozen Commit:** `dfe86063f051a940d3c1328b059bea7ecf24ffc0`

---

## 1. Multi-Layer Deterministic Verification

`AnalyticalVerifier` validates analytical outputs across four deterministic layers:

1. **Intent Layer (`verify_intent_ir`):** Verifies `catalog_validated == True`, non-empty approved `metric_ids`, and valid `top_n` bounds.
2. **Plan Layer (`verify_plan`):** Enforces `len(plan.steps) <= budget.max_db_steps` (`4`), non-empty `expected_grain`, and non-empty `metric_ids` per `PlanStep`.
3. **Result & Arithmetic Layer (`verify_result_against_ir`):** Uses `Decimal` arithmetic (`quantize(Decimal("0.01"))`) to verify `current_total - previous_total == overall_change`, full contribution reconciliation (`abs(reconciliation_delta) <= 0.05` across all eligible groups independently of `top_n`), and `len(top_contributors) <= ir.top_n`.
4. **Report & Chart Layer (`verify_report`):** Runs `verify_report_numerical_integrity` and confirms `chart_configs` group labels match verified `contribution_analysis.top_contributors`.
