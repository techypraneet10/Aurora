# AURORA V2 — Controlled Optimization Experiments

All experiments were executed on development cases (`docs/v2/evaluation/phase4_experiments_and_v1_v2.json`), never on held-out cases.

## Experiment A — Schema Context Optimization
- **Hypothesis:** Focused Semantic Catalog context reduces prompt size vs full raw schema.
- **Measurements:** Full schema JSON = `59,929` chars; Focused Semantic Catalog context (mean of `dev_01`–`dev_05`) = `2,315.0` chars (**`96.14%` reduction**).
- **Security Impact:** Also prevents unauthorized table metadata from reaching Gemini.
- **Conclusion:** Retained (`semantic_catalog_service.generate_relevant_context`).

## Experiment E — PostgreSQL Query Performance (`EXPLAIN ANALYZE`)
- `dev_02` (merchandise revenue): planning `4.556 ms`, execution `636.423 ms`.
- `dev_06` (top 5 states): planning `21.985 ms`, execution `1,140.059 ms`.
- `dev_12` (2018-Q1 vs Q2 totals): planning `5.249 ms`, execution `141.504 ms`.
- **Security:** `EXPLAIN ANALYZE` executed only on reviewed reference SQL, never on untrusted SQL.

## Experiment F — Prompt Caching (`dev_01`, 3 warm repetitions)
- **Cold execution:** `4,676.15 ms`
- **Warm repetitions:** `882.22 ms`, `2,001.73 ms`, `1,481.35 ms` (**mean `1,455.10 ms`**, `68.9%` faster).
- **Security Constraint:** Any production multi-tenant cache must include `workspace_id`, `dataset_version`, and `catalog_version` in the cache key.
