# AURORA
### Autonomous Understanding, Reasoning, Observation and Reliable Analytics

[![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.162.0-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![LangGraph](https://img.shields.io/badge/LangGraph-1.2.18-FF6F00?style=flat-square)](https://langchain-ai.github.io/langgraph/)
[![React](https://img.shields.io/badge/React-19.3-61DAFB?style=flat-square&logo=react&logoColor=black)](https://react.dev)
[![TypeScript](https://img.shields.io/badge/TypeScript-7.0-3178C6?style=flat-square&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Vite](https://img.shields.io/badge/Vite-8.3-646CFF?style=flat-square&logo=vite&logoColor=white)](https://vitejs.dev/)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?style=flat-square&logo=docker&logoColor=white)](https://docker.com)

**AURORA** is a research-oriented autonomous business intelligence application that transforms raw transactional telemetry into verifiable executive strategy. Combining a multi-agent **LangGraph** StateGraph workflow, **Google Gemini 2.5** autonomous reasoning, **Pandas** exploratory profiling, **Scikit-Learn** unsupervised clustering, and an ultra-modern glassmorphic **React** dashboard shell.

---

## Architecture Overview

```mermaid
graph TD
    UI[React 19 + TypeScript + Vite Dashboard] -->|HTTP / JSON| FastAPI[FastAPI ASGI Backend :8000]

    subgraph Backend_Architecture [AURORA Core Services]
        FastAPI --> CORS[CORS Middleware]
        FastAPI --> Endpoints[API Endpoints /api/v1]
        Endpoints --> HealthEndpoint[/health & /diagnostics]
        Endpoints --> AnalyticsEndpoint[/analytics/overview & /clustering]
        Endpoints --> AgentEndpoint[/agents/run & /sessions]

        AgentEndpoint --> LangGraphEngine[LangGraph StateGraph Workflow]
        LangGraphEngine --> Planner[1. Research Planner Node]
        LangGraphEngine --> Analyst[2. Statistical Analyst Node]
        LangGraphEngine --> Reporter[3. Executive Reporter Node]

        Analyst --> DataService[Pandas & Scikit-Learn Engine]
        DataService --> OlistData[(Olist Brazilian E-Commerce CSVs)]

        Planner --> GeminiService[Google GenAI SDK - Backend Only]
        Analyst --> GeminiService
        Reporter --> GeminiService

        AgentEndpoint --> SQLite[(SQLite Database aurora.db)]
    end

    GeminiService -.->|Authenticated HTTPS| GoogleAI[Google Gemini 2.5 Flash]
```

---

## Monorepo Project Structure

```text
Aurora/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   └── v1/
│   │   │       ├── endpoints/
│   │   │       │   ├── agents.py       # LangGraph agent runner & session history
│   │   │       │   ├── analytics.py    # KPIs, summaries, KMeans clustering, orders
│   │   │       │   └── health.py       # Comprehensive health & diagnostic probe
│   │   │       └── api.py              # Router aggregation
│   │   ├── agents/
│   │   │   ├── state.py                # TypedDict AuroraAgentState
│   │   │   ├── planner.py              # Research hypothesis & plan formulation
│   │   │   ├── analyst.py              # Empirical computation & scikit-learn
│   │   │   └── reporter.py             # Executive markdown report synthesis
│   │   ├── graph/
│   │   │   └── workflow.py             # LangGraph StateGraph (START -> Planner -> Analyst -> Reporter -> END)
│   │   ├── database/
│   │   │   ├── base.py                 # DeclarativeBase
│   │   │   └── session.py              # Async SQLAlchemy engine & sessionmaker
│   │   ├── models/
│   │   │   └── audit.py                # SQLite ORM models for sessions and traces
│   │   ├── schemas/
│   │   │   ├── health.py               # Health & diagnostics schemas
│   │   │   ├── analytics.py            # Overview, statistics & clustering schemas
│   │   │   └── agent.py                # Agent request, trace & report schemas
│   │   ├── services/
│   │   │   ├── gemini_client.py        # Official Google GenAI SDK (Zero mock fake responses)
│   │   │   └── dataset_service.py      # Pandas EDA & Scikit-Learn KMeans clustering
│   │   ├── utils/
│   │   │   └── logger.py               # Structured logging utility
│   │   ├── config.py                   # Pydantic v2 Settings & environment parsing
│   │   └── main.py                     # FastAPI application factory, lifespan & CORS
│   ├── data/
│   │   └── olist/                      # Brazilian E-Commerce dataset & sample_orders.csv
│   ├── requirements.txt                # Python 3.11 dependencies
│   ├── Dockerfile                      # Backend container definition
│   ├── .env.example                    # Environment configuration template
│   └── .env                            # Local configuration (secrets isolated)
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── Header.tsx              # Status pills, backend diagnostic indicators
│   │   │   ├── Sidebar.tsx             # Aurora navigation, branding, active glow
│   │   │   ├── StatCard.tsx            # Glassmorphic KPI cards
│   │   │   ├── InteractiveChart.tsx    # Category bars, state density & payment charts
│   │   │   ├── AgentTerminal.tsx       # Live LangGraph stepper & nanosecond trace log
│   │   │   ├── ReportViewer.tsx        # Markdown report formatter with copy utility
│   │   │   └── DatasetTable.tsx        # Searchable record inspector
│   │   ├── pages/
│   │   │   ├── Dashboard.tsx           # Executive Command Center
│   │   │   ├── AgentWorkflow.tsx       # Autonomous Research Lab
│   │   │   ├── AnalyticsPage.tsx       # Statistical modeling, KMeans & Pearson correlations
│   │   │   ├── DatasetExplorer.tsx     # Olist schemas & records explorer
│   │   │   └── SettingsPage.tsx        # System diagnostics & Gemini configuration
│   │   ├── services/
│   │   │   └── api.ts                  # Typed API client for FastAPI
│   │   ├── types/
│   │   │   └── index.ts                # TypeScript domain models
│   │   ├── hooks/
│   │   │   ├── useHealth.ts            # Health polling & liveness hook
│   │   │   └── useAnalytics.ts         # Dataset summary & overview hook
│   │   ├── App.tsx                     # Main layout & router shell
│   │   ├── index.css                   # Obsidian & Aurora glassmorphism design system
│   │   └── main.tsx                    # React 19 mount point
│   ├── package.json
│   ├── Dockerfile                      # Multi-stage production container
│   ├── nginx.conf                      # Nginx reverse proxy configuration
│   └── .env.example
├── tests/
│   ├── test_health.py                  # API health check and ping tests
│   ├── test_dataset.py                 # Dataset summary and KMeans clustering tests
│   └── test_agent_graph.py             # 3-node LangGraph workflow execution test
├── documentation/
│   ├── ARCHITECTURE.md                 # Deep technical architecture & specifications
│   └── GETTING_STARTED.md              # Detailed local & production setup guide
├── docker-compose.yml                  # Multi-service stack (backend + frontend)
├── .gitignore
└── README.md
```

---

## Quick Setup Instructions

### 1. Backend Setup (FastAPI & Python 3.11)
```bash
# Navigate to backend directory
cd backend

# Create virtual environment
python -m venv .venv

# Activate virtual environment
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# Windows (CMD):
.venv\Scripts\activate.bat
# Linux / macOS:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Create .env from template
copy .env.example .env

# Run FastAPI backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
- API Health Status: [http://localhost:8000/api/v1/health](http://localhost:8000/api/v1/health)
- Swagger OpenAPI Docs: [http://localhost:8000/api/v1/docs](http://localhost:8000/api/v1/docs)

### 2. Frontend Setup (React, TypeScript & Vite)
```bash
# In a new terminal, navigate to frontend directory
cd frontend

# Install npm packages
npm install

# Create .env from template
copy .env.example .env

# Start Vite dev server
npm run dev
```
- Web Application: [http://localhost:5173](http://localhost:5173)

### 3. Automated Test Suite
From the repository root:
```bash
backend\.venv\Scripts\pytest.exe tests -v
```
All 6 tests validate health probes, exploratory analytics, Scikit-Learn clustering, and LangGraph workflow execution.

---

## Docker Deployment
```bash
# Build and run complete stack
docker-compose up --build -d
```
- Frontend: [http://localhost:3000](http://localhost:3000)
- Backend: [http://localhost:8000](http://localhost:8000)

---

## Honest AI Integration (Zero Mock Placeholders)
AURORA strictly follows authentic generative AI principles:
- **No Mock Answers**: The system never simulates or fakes LLM responses.
- **Empirical Fallback**: If `GEMINI_API_KEY` is not provided in `backend/.env`, AURORA clearly signals in the UI that it is running in deterministic empirical statistical mode (Pandas & Scikit-Learn) with audit traces.
- **Live Generative Synthesis**: Supplying a free API key from [Google AI Studio](https://aistudio.google.com/) unlocks real-time autonomous reasoning driven by `gemini-2.5-flash`.
