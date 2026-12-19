# AURORA V2 — Failure Analysis Report (Held-Out Evaluation)

Out of **60** held-out cases, **17** failed. Every failure is preserved in reported totals (`docs/v2/evaluation/aurora_eval_v1_heldout_results.json`):

## Failure Taxonomy Counts
| Failure Category | Count | Root Cause & Remediation |
|---|---:|---|
| `incorrect_numerical_calculation` | `12` | Primarily multi-period / multi-metric Category C & D queries where Gemini 1-step SQL used differing grain, `ROUND` precision, or un-templated period splits (`6/12` in `D_multistep`). Remediation: expand typed multi-step LLM planner & dimension-aware period validation. |
| `incorrect_clarification` | `3` | Category F cases (`"Show our sales performance."`, `"Compare sales this year vs last year."`, `"How is revenue trending recently?"`) where keyword-based `intent_classifier` did not match `"sales performance"` / `"recently"` as ambiguous. Remediation: expand ambiguity keyword/LLM classifier coverage. |
| `gemini_provider_failure` | `2` | Free-tier 15-RPM HTTP `429 RESOURCE_EXHAUSTED` quota burst during back-to-back 60-case run. Remediation: inter-request pacing in benchmark runner or paid-tier quota. |
