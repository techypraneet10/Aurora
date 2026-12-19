# AURORA V2 — Benchmark Dataset Card (`AURORA Olist Internal Analytics Evaluation v1.0`)

- **Dataset Version:** `1.0.0` (PostgreSQL 16.8, `1,550,922` rows across 9 Olist tables)
- **Catalog Version:** `2.0.0`
- **Development Split (`docs/v2/evaluation/aurora_eval_v1_dev.jsonl`):** `20` cases (`SHA-256`: `456afd968b1252afb319f739aa394506b9d057831aa3bece306cdc65ba4966e0`)
- **Held-Out Split (`docs/v2/evaluation/aurora_eval_v1_heldout.jsonl`):** `60` cases (`SHA-256`: `f5a854689dcf134557ada405018972e4c236ce3b18ef3f20d3a124d87af30a3a`)
  - `A_basic`: `12` cases
  - `B_joins`: `10` cases
  - `C_trends`: `8` cases
  - `D_multistep`: `12` cases
  - `E_stats_evidence`: `6` cases
  - `F_clarification`: `6` cases
  - `G_auth_safety`: `6` cases

All `reference_sql` queries were executed against `aurora_analytics` (`aurora-postgres`) to freeze ground-truth values. Disjoint question sets prevent paraphrase leakage between splits.
