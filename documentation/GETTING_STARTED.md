# AURORA Getting Started Guide

This guide details the exact steps to install, configure, test, and run AURORA on your local development machine or via Docker.

---

## Prerequisites

- **Python**: 3.11.x
- **Node.js**: v20+ or v22+
- **npm**: v10+
- **Git**
- *(Optional)* **Docker & Docker Compose**

---

## 1. Backend Setup

### Step 1.1: Create & Activate Virtual Environment
```bash
# From repository root
cd backend
python -m venv .venv

# On Windows (PowerShell):
.venv\Scripts\Activate.ps1
# On Windows (CMD):
.venv\Scripts\activate.bat
# On macOS / Linux:
source .venv/bin/activate
```

### Step 1.2: Install Python Dependencies
```bash
pip install -r requirements.txt
```

### Step 1.3: Configure Environment Variables
Copy `.env.example` to `.env`:
```bash
# On Windows (PowerShell):
Copy-Item .env.example .env
# On macOS / Linux:
cp .env.example .env
```

Edit `backend/.env`:
```ini
PROJECT_NAME=AURORA
VERSION=0.1.0
ENVIRONMENT=development
DEBUG=true

# CORS Allowed Origins
BACKEND_CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000

# SQLite Async Connection
DATABASE_URL=sqlite+aiosqlite:///./aurora.db

# Google Gemini API Key (Obtain from https://aistudio.google.com/)
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash
```

### Step 1.4: Run Backend Server
```bash
# Make sure virtualenv is activated and you are in the backend directory
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
- API Health Endpoint: [http://localhost:8000/api/v1/health](http://localhost:8000/api/v1/health)
- Interactive Swagger Docs: [http://localhost:8000/api/v1/docs](http://localhost:8000/api/v1/docs)

---

## 2. Frontend Setup

### Step 2.1: Install NPM Packages
```bash
# From repository root
cd frontend
npm install
```

### Step 2.2: Configure Environment
Copy `.env.example` to `.env`:
```bash
# On Windows (PowerShell):
Copy-Item .env.example .env
# On macOS / Linux:
cp .env.example .env
```

### Step 2.3: Start Vite Dev Server
```bash
npm run dev
```
Open [http://localhost:5173](http://localhost:5173) in your browser.

---

## 3. Running Automated Tests

Run the full pytest test suite from repository root:
```bash
# Using the backend virtual environment:
backend\.venv\Scripts\pytest.exe tests -v
```

All 6 test cases test:
1. Health endpoint response and status
2. Ping liveness probe
3. Dataset exploratory profiling
4. High-level business intelligence KPIs
5. Scikit-Learn KMeans clustering
6. Full 3-node LangGraph multi-agent research workflow

---

## 4. Running with Docker Compose

To run the complete full-stack environment with Docker:
```bash
# Build and run containers
docker-compose up --build

# Run in background (detached mode)
docker-compose up -d
```
- Frontend: [http://localhost:3000](http://localhost:3000)
- Backend: [http://localhost:8000](http://localhost:8000)
- API Docs: [http://localhost:8000/api/v1/docs](http://localhost:8000/api/v1/docs)
