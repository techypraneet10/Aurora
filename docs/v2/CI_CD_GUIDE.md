# AURORA V2 — CI/CD Pipeline Guide

Workflow defined in `.github/workflows/ci.yml` (YAML syntax validated locally; **Hosted GitHub Actions execution: `NOT TESTED`** until branch is pushed):

1. **`backend-and-postgres`:** Spins up `postgres:16.8-alpine`, runs `alembic upgrade head`, runs deterministic backend/security tests (no Gemini key required), and runs `pip-audit -r backend/requirements.txt`.
2. **`frontend-build-and-audit`:** Runs `npm ci`, `npm run build` (`tsc -b && vite build`), and `npm audit --omit=dev`.
3. **`docker-build-verify`:** Builds `./backend` and `./frontend` Docker images.
4. **`live-ai-eval` (`workflow_dispatch` only):** Requires explicit `run_live_ai: true` input and `GEMINI_API_KEY` secret; never runs on untrusted PRs.
