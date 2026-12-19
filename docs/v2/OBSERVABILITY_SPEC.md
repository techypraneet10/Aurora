# AURORA V2 — Observability & Token Accounting Specification

## 1. Root Trace & 9-Stage Spans
Each V2 investigation creates one root `InvestigationTraceRecord` (`trace_id`, `run_id`, `investigation_id`, `pseudonymized_user_id`, `workspace_id`, `dataset_version`, `catalog_version`, `model_id`, `prompt_version`, `execution_mode`, `final_status`) containing:
- **Stage Spans (`spans.stages`):** All 9 LangGraph stages (`intent_classifier` through `investigation_reporter`) with actual `duration_ms`, `status`, `retries`, and `fallback_used`.
- **Child Spans (`spans.children`):** Database step spans (`step_id`, `sql_source`, `execution_time_ms`, `row_count`, `retry_count`).

---

## 2. Provider-Reported Token & Cost Accounting
- `GeminiService.generate_text` extracts `response.usage_metadata` (`prompt_token_count`, `candidates_token_count`, `cached_content_token_count`, `thoughts_token_count`, `total_token_count`).
- When usage metadata is unavailable (e.g. deterministic template or fallback), `tokens_available = False` and token/cost fields remain `NULL` (`Unavailable` in UI) — **never estimated or fabricated**.
- `estimate_cost_usd` uses versioned reference rates (`gemini-3.5-flash-lite`: `$0.10/1M` input, `$0.40/1M` output, `$0.025/1M` cached input) and represents **estimated API cost**, not billed invoice cost.
