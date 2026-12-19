# AURORA — Phase 7 Failure Root-Cause Diagnosis Report

**Evaluated Artifacts:**
- `docs/v2/evaluation/aurora_eval_v2_phase6_final_unseen_results.json` (`33/42` passed, `9` failed)
- `docs/v2/evaluation/aurora_eval_v2_phase6_final_unseen.jsonl`
- `docs/v2/evaluation/aurora_eval_v2_release_results.json` (`27/30` passed, `3` failed)

---

## 1. Root-Cause Summary of the 9 Unseen Failures

All 9 failures in `phase6_final_unseen` cluster into **4 generalizable engineering root causes** (zero evaluator defects, zero provider failures):

| Case ID(s) | Category | Question Pattern | Verified Root Cause | Classification |
|---|---|---|---|---|
| `u6_16` | `C_trends` | `"How many orders were placed in Q4 2017?"` | `deterministic_compiler.py` `QUARTER_PATTERN` only matched `YYYY-QN` (`2017-Q4`), missing `QN YYYY` (`Q4 2017`); fell back to year-only regex (`2017` -> `45,101` instead of `17,848`). | **Incorrect temporal interpretation** |
| `u6_17`, `u6_27`, `u6_28` | `C_trends`, `D_multistep` | `"What is the total merchandise revenue and order count for housewares / telephony / auto in 2018-Q1 / 2018-Q2?"` | `deterministic_compiler.py` `CATEGORY_SLUG_PATTERN` (`[a-z]+_[a-z_]+`) only matched underscore-separated category slugs (`computers_accessories`) and silently ignored single-word Olist categories (`housewares`, `telephony`, `auto`), compiling unfiltered quarter totals. | **Missing or unrequested filters** |
| `u6_23`, `u6_24`, `u6_25`, `u6_26` | `D_multistep` | `"Compare merchandise revenue by product category across 2018-Q1 vs 2018-Q2 and identify the top 2/3/5/10 contributors."` | `intent_classifier.py` checked `"quarter" in ql` to set `is_quarter_comparison` and `comparison_periods`, missing explicit `2018-Q1 vs 2018-Q2` syntax without the word `"quarter"`; `planner.py` then routed to 1-step LLM instead of the 3-step `contribution_analysis` DAG. | **Incorrect investigation decomposition** |
| `u6_35` | `F_clarification` | `"What is our EBITDA margin?"` | `intent_classifier.py` `UNSUPPORTED_MARKERS` included `profit`, `profit margin`, `cogs`, `cac`, `refund`, `churn`, but lacked `ebitda` and general `margin`/`operating margin` markers. | **Incorrect clarification** |

### Overlapping Answerable & Multi-Step Failures
- `u6_23`–`u6_26` (`D_multistep`) and `u6_27`–`u6_28` (`D_multistep`) account for **6/6** of the `D_multistep` failures and **6/8** of the answerable execution accuracy failures (`26/34`).
- Additionally, `release_v2` regression (`27/30`) surfaced two related generalizable gaps: `rel_06` (`"December 2017"` month-year temporal parsing missing in `deterministic_compiler.py` -> `45,101` instead of `5,673`) and `rel_05` (`order_status = 'shipped'` blocked by `SemanticIntentContract` because only `delivered`/`canceled` were recognized).

---

## 2. Finding-by-Finding Remediation Plan

1. **Temporal Parsing Generalization (`intent_classifier.py` & `deterministic_compiler.py`):**
   - Support both `YYYY-QN` (`2017-Q4`) and `QN YYYY` (`Q4 2017`, `Q4-2017`), plus month-year (`December 2017`, `Dec 2017`, `2017-12`) in deterministic temporal extraction.
   - Extract explicit comparison quarter pairs (e.g., `2018-Q1 vs 2018-Q2`, `Q1 2018 vs Q2 2018`) regardless of whether the literal word `"quarter"` appears.
2. **Catalog-Backed Category & Status Filter Resolution (`deterministic_compiler.py` & `intent_classifier.py`):**
   - Load all `71` English product categories from `product_category_name_translation` (cached in-memory via `semantic_catalog_service` / DB or static fallback list of all 71 Olist English categories) so single-word categories (`housewares`, `telephony`, `auto`, `electronics`, etc.) are never silently dropped.
   - Never silently drop a detected filter or compile a broader unfiltered query when an explicit category/month/quarter token is present.
   - Recognize all valid Olist `order_status` values (`delivered`, `shipped`, `invoiced`, `processing`, `canceled`, `unavailable`, `created`, `approved`) in `build_semantic_intent_contract`.
3. **Unsupported Financial Metrics Guard (`intent_classifier.py`):**
   - Add `ebitda`, `operating margin`, `gross margin`, `contribution margin`, `margin`, `roi`, `return on investment`, `ltv`, `lifetime value` to `UNSUPPORTED_MARKERS` with clear dataset-grounded explanations.
4. **Multi-Step Investigation Decomposition (`planner.py` & `sql_and_execution.py`):**
   - Ensure `period_comparison` / `contribution_analysis` with extracted `comparison_periods` (any two quarters `q1, q2`) routes to the deterministic 3-step DAG (`step_1` eligibility, `step_2` period totals, `step_3` dimension breakdown + `compute_contribution_analysis`), supporting both `customer_state` and `product_category` and arbitrary `top_n`.
   - Parameterize `sql_and_execution.py` `step_2` and `step_3` with the extracted `(q1, q2)` bounds rather than hardcoding `2018-Q1` and `2018-Q2`.
5. **Background Investigation Polling Race (`investigations.py` & `AgentWorkflow.tsx`):**
   - Persist `InvestigationRun` synchronously in `create_investigation` (`await db.commit()` before scheduling `asyncio.create_task` and returning `run_id`), eliminating the 404 race on immediate status polling.
