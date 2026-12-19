# AURORA V2 — Final Benchmark Verification

## 1. Original Internal Evaluation (Phase 4 Baseline, Frozen)

- **20-case Development set:** `20/20` passed (`100%`).
- **60-case Held-out set (`Previously Inspected`):** `43/60` (`71.67%`) overall; `34/48` answerable execution accuracy; `46/48` SQL execution success; `6/12` multi-step; `3/6` clarification; `6/6` authorization; `0/2` fallback correctness.
- **Errata verified:** `PHASE4_EVALUATION_ERRATA.md` and `runner.py` fix (`corr_succeeded`) confirmed.

## 2. Fresh 30-Case Release Evaluation (`aurora_eval_v2_release.jsonl`)

- **Checksum:** `9a96145e1da974e90f76b7483cff2b1288938c7ba3e098da460ea4e67fe3b946`
- **Results (`aurora_eval_v2_release_results.json`):**
  - Overall: `25/30` (`83.33%`)
  - Answerable SQL validity & execution: `20/20` (`100%`)
  - Answerable execution accuracy: `15/20` (`75.0%`)
  - First-pass accuracy: `13/20` (`65.0%`)
  - Fallback correctness: `2/2` (`100%`)
  - Clarification & unsupported: `5/5` (`100%`)
  - Authorization & safety: `5/5` (`100%`)
  - Multi-step investigations: `2/3` (`66.67%`)
  - Provider failures: `0` (4.3s pacing)
  - Tokens & estimated cost: `27,551` tokens (`19,482` in / `8,069` out), `$0.005176` estimated USD (`pricing.py` reference rates, not billed invoice).
  - Latency: `p50 = 8,502.97 ms`, `p95 = 11,623.56 ms` (combines fast clarification/auth rejections `2.2 ms` with live Gemini SQL queries up to `16,458.63 ms`).

## 3. Root-Cause Analysis of the 5 Failed Release Cases

All 5 failures were `incorrect_numerical_calculation` (valid SQL executed, but business definition drifted):
1. **`rel_10` (Top 3 seller cities):** Expected `curitiba` = `470,759.82`; got `curitiba, PR` = `467,821.52` (LLM grouped by `(seller_city, seller_state)` instead of `seller_city`).
2. **`rel_12` (2017 vs 2018 merchandise revenue):** Expected 2017 = `6,155,806.98`; got `5,962,902.01` (LLM added unrequested `order_status = 'delivered'` filter — ~3.1% understatement).
3. **`rel_13` (Review score 1 vs 5 count):** Expected score 1 = `11,424`; got `11,282` (LLM deduplicated `review_id` or inner-joined `orders`, dropping 142 rows due to 789 duplicate `review_id` groups).
4. **`rel_16` (`computers_accessories` 2018-Q1):** Expected `{orders_cnt: 2032, rev: 269786.21}`; mismatched due to unrequested `delivered` filter / order count grain drift.
5. **`rel_20` (Bahia 2018-Q1 revenue):** Expected `106,023.70`; got `105,503.00` (unrequested `delivered` filter).

**Financial correctness risk:** Medium-High for uncurated NL2SQL queries because the LLM occasionally injects `order_status = 'delivered'` or extra `GROUP BY` columns when not constrained by a deterministic metric template.
