# AURORA — Phase 7 Semantic Generalization Report

**Frozen Application Commit:** `f3af7160eaeae5c51b3540057732e948ca627308` (`feature/aurora-v2`)  
**Regression Tests:** `tests/test_phase7_generalization.py` (`4 passed in 3.32s`)

---

## 1. Generalizable Improvements Implemented

1. **Catalog-Backed Product Category Resolution (`backend/app/semantic/deterministic_compiler.py`):**
   - Replaced the underscore-only regex (`[a-z]+_[a-z_]+`) with `KNOWN_PRODUCT_CATEGORIES`, containing all **71** English product categories queried from PostgreSQL `product_category_name_translation`, matched longest-first with word boundaries (`\b...\b`).
   - Resolves single-word categories (`housewares`, `telephony`, `auto`, `electronics`, `perfumery`, `toys`, `stationery`) as well as multi-word slugs (`watches_gifts`, `bed_bath_table`, `furniture_decor`, `cool_stuff`).
   - Any unrecognized `snake_case` category token causes `compile_deterministic_sql` to return `None` rather than silently dropping the filter.

2. **Generalized Temporal Extraction (`deterministic_compiler.py` & `intent_classifier.py`):**
   - Supports both `YYYY-QN` (`2017-Q4`) and `QN YYYY` / `QN-YYYY` (`Q4 2017`, `Q1 2018`) via `QUARTER_PATTERN` and `QUARTER_REV_PATTERN`.
   - Supports `Month YYYY` (`December 2017`, `November 2017`, `March 2018`) and `YYYY-MM` (`2018-01`) via `MONTH_NAME_PATTERN` and `YEAR_MONTH_PATTERN`.

3. **Explicit `order_status` Contract Recognition (`intent_classifier.py`):**
   - `build_semantic_intent_contract` now recognizes all valid Olist `order_status` values (`delivered`, `shipped`, `invoiced`, `processing`, `canceled`, `cancelled`, `unavailable`, `created`, `approved`) when explicitly requested, preventing false rejections by `SQLValidator.validate_semantic_contract`.

4. **Expanded Unsupported Financial Metrics Guard (`intent_classifier.py`):**
   - Added word-boundary matching for `ebitda`, `operating margin`, `gross margin`, `contribution margin`, `margin`, `roi`, `return on investment`, `ltv`, and `lifetime value` in `UNSUPPORTED_MARKERS` so Olist does not invent cost/margin definitions.
