# Public Repository Export Manifest

**Export Directory:** `C:\Users\Praneet\OneDrive\Desktop\Documents\Aurora\AURORA-Public-Export`  
**Source Branch:** `feature/aurora-v2` (integrated at `ab7813f`)  
**Total Exported Files:** `384`  
**Total Export Size:** `8.02 MB`  
**Largest Exported File:** `docs/v2/screenshots/login_screen.png` (`1,238,363` bytes / ~1.18 MiB)

## 1. Included Categories
- Backend FastAPI source, LangGraph workflow, semantic catalog, security/OAuth/MCP services (`backend/app/`)
- Alembic migrations `001`–`006` (`backend/alembic/`)
- Dataset ingestion & role-hardening scripts (`backend/scripts/`)
- Dependency manifests (`backend/requirements.txt`, `backend/requirements-lock.txt`)
- React 19 + TypeScript frontend (`frontend/src/`, `frontend/nginx.conf`, `frontend/package*.json`)
- Automated test suite (`tests/` — 105 tests)
- Docker & Compose definitions (`docker-compose.yml`, `docker-compose.prod.yml`, `backend/Dockerfile`, `frontend/Dockerfile`)
- Environment templates (`.env.example`, `backend/.env.example`)
- Modernized `README.md`, approved screenshots (`docs/v2/screenshots_auth/`, `docs/v2/screenshots_rebrand/`), and release/setup documentation (`docs/v2/`)

## 2. Excluded Sensitive & Large Artifacts
- Raw Olist CSV files (`backend/data/olist/*.csv`)
- SQLite databases (`backend/aurora.db`, `aurora.db`)
- Local `.env` files and secrets
- Python `.venv`, `node_modules`, `dist/`, `__pycache__/`, `.pytest_cache/`
- Binary `.docx` / `.pdf` report exports and untracked `docs/screenshots/`

## 3. Reconstruction Instructions
The exported directory can be reconstructed end-to-end by downloading the Olist Brazilian E-Commerce dataset from Kaggle (`CC BY-NC-SA 4.0`) into `backend/data/olist/` and running `alembic upgrade head`, `scripts/harden_postgres_roles.py`, `scripts/migrate_sqlite_to_postgres.py`, and `scripts/reconcile_sqlite_postgres.py`.
