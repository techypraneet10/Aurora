# AURORA V2 — Semantic Regression Report (Phase 5.1)

## 1. Targeted Regression on the 5 Failed Release Cases

The 5 cases that failed in `aurora_eval_v2_release.jsonl` (`rel_10`, `rel_12`, `rel_13`, `rel_16`, `rel_20`) were retested as targeted regression cases after deploying `SemanticIntentContract` and `SQLValidator.validate_semantic_contract` (the original 30-case release benchmark artifact remains frozen and unmodified):

| Case ID | Question Summary | Phase 5 Result | Phase 5.1 Result | Status |
|---|---|---|---|---|
| `rel_10` | Top 3 seller cities by merchandise revenue | `467,821.52` (`seller_state` added to `GROUP BY`) | Semantic guard rejected `seller_state`; bounded correction returned `470,759.82` | **PASS** (exact match) |
| `rel_12` | 2017 vs 2018 merchandise revenue | `5,962,902.01` (unrequested `delivered` filter) | Semantic guard rejected `order_status = 'delivered'`; bounded correction returned `6,155,806.98` | **PASS** (exact match) |
| `rel_13` | Reviews with score 1 vs score 5 | `11,282` | Returned `11,424` and `57,328` | **PASS** (exact match) |
| `rel_16` | `computers_accessories` 2018-Q1 revenue & orders | Mismatch | `267,645.70` / `2,018` vs expected `269,786.21` / `2,032` | **FAIL** (non-`delivered` filter/timestamp drift) |
| `rel_20` | Bahia (BA) 2018-Q1 merchandise revenue | `105,503.00` | `105,503.00` vs expected `106,023.70` | **FAIL** (non-`delivered` filter/timestamp drift) |

- **Targeted regression summary:** `3/5` previously failed cases now match exact reference figures (`rel_10`, `rel_12`, `rel_13`); `2/5` (`rel_16`, `rel_20`) still exhibit non-status filter or timestamp column drift (`order_approved_at` / `!= 'canceled'`).
- **Deterministic unit tests (`tests/test_phase5_1_remediation.py`):** 5/5 passed (production superuser rejection, `aurora_app` runtime identity + write denial, semantic validator rules, and bounded correction recovery).
