# AURORA V2 — AWS Staging Deployment Architecture

> **Status:** Deployment-ready configuration & architecture; **Actual AWS Deployment: `NOT TESTED`** (no paid AWS resources created).

## 1. Cost-Conscious Single-Node Staging Architecture
- **Compute:** 1 × AWS EC2 `t3.medium` (2 vCPU, 4 GB RAM, Ubuntu 24.04 LTS) running Docker Compose (`docker-compose.prod.yml`).
- **Reverse Proxy:** Nginx (`frontend/nginx.conf`) on port `80` (or `443` with ACM/Let's Encrypt TLS when a domain is attached), proxying `/api/` to `backend:8000` with `2 MB` body limit and security headers.
- **Backend:** Single-worker Uvicorn (`--workers 1`) enforcing process-local rate limits and `_ACTIVE_TASKS` consistency.
- **Database:** `postgres:16.8-alpine` on private bridge network `aurora_private` (port `5432` **never** exposed in EC2 Security Group), backed by EBS `gp3` persistent volume.
- **Secrets:** Injected via AWS Systems Manager Parameter Store / `.env` outside container images (`AUTH_SECRET_KEY`, `POSTGRES_PASSWORD`, `POSTGRES_ANALYTICS_PASSWORD`, `GEMINI_API_KEY`).
- **Admin Access:** AWS SSM Session Manager (avoiding public SSH port `22`).
