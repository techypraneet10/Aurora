# AURORA V2 — LLMOps Architecture

## 1. Overview
AURORA V2 Phase 4 adds privacy-safe observability, provider-reported token & cost accounting, and a reproducible 80-case evaluation framework on top of the authenticated Phase 3 platform.

```mermaid
flowchart LR
    API["FastAPI /investigations & /llmops"] --> LG["9-Stage LangGraph V2"]
    LG -->|"usage_metadata"| GEM["GeminiService\n(gemini-3.5-flash-lite)"]
    LG -->|"build_trace_payload\n(redact_sensitive)"| OBS["ObservabilityService"]
    OBS -->|"Local Structured Fallback"| DB[("investigation_traces\nbenchmark_runs")]
    OBS -->|"Optional (LANGFUSE_ENABLED=true)"| LF["Langfuse SDK 3.15.0"]
    EVAL["Evaluation Runner\n(20 Dev + 60 Held-Out)"] --> LG
    EVAL -->|"Exact Numerators/Denominators"| DB
```

---

## 2. Core Components
- **Observability (`backend/app/llmops/observability.py`):** Supports `disabled`, `local_structured`, and `langfuse` modes with strict failure isolation.
- **Pricing (`backend/app/llmops/pricing.py`):** Versioned reference rates (`2026-12-gemini-est`) returning `None` when provider token counts are unavailable.
- **Evaluation Harness (`backend/app/evaluation/`):** Typed `EvaluationCase`, result normalizer (`compare_records`), failure taxonomy, and reproducible `runner.py`.
- **LLMOps APIs & UI (`backend/app/api/v1/endpoints/llmops.py`, `frontend/src/components/AIPerformancePanel.tsx`):** Workspace-scoped trace explorer, benchmark explorer, and latency/token KPIs.
