# AURORA V2 — Langfuse Integration Guide

## 1. SDK & Configuration
- **Pinned SDK:** `langfuse>=2.50.0,<4.0.0` (verified `3.15.0` installed).
- **Environment Variables (`backend/.env`):**
  - `LANGFUSE_ENABLED=false` (default local structured mode)
  - `LANGFUSE_PUBLIC_KEY=<your_public_key>`
  - `LANGFUSE_SECRET_KEY=<your_secret_key>`
  - `LANGFUSE_HOST=https://cloud.langfuse.com` (or self-hosted URL)
  - `TELEMETRY_CAPTURE_CONTENT=false` (privacy-safe default)

## 2. Supported Modes
1. **`local_structured` (default when `LANGFUSE_ENABLED=false`):** Persists privacy-redacted root trace, 9-stage spans, and token/cost accounting in `investigation_traces`.
2. **`langfuse` (when `LANGFUSE_ENABLED=true` and keys are set):** Initializes `langfuse.Langfuse` and exports redacted traces/spans/generation usage.
3. **`disabled` (when `LANGFUSE_ENABLED=true` without keys):** Safely skips Langfuse export without raising.

> **Current Environment Note:** Neither `LANGFUSE_PUBLIC_KEY` nor `LANGFUSE_SECRET_KEY` is configured in the local `.env`. The Langfuse integration contract is unit-tested with mocked clients, while live external Langfuse ingestion is marked **`NOT TESTED`**.
