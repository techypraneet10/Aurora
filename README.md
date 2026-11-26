# AURORA
### Autonomous Understanding, Reasoning, Observation and Reliable Analytics
**Multi-Agent AI Business Intelligence & Data Analytics Platform**

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-Async_REST-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![LangGraph](https://img.shields.io/badge/LangGraph-Multi--Agent_DAG-FF6F00?style=flat-square)](https://langchain-ai.github.io/langgraph/)
[![Google Gemini](https://img.shields.io/badge/Google_Gemini-GenAI_SDK-8E75C2?style=flat-square&logo=google&logoColor=white)](https://ai.google.dev/)
[![SQLGlot](https://img.shields.io/badge/SQLGlot-AST_Security-0284C7?style=flat-square)](https://sqlglot.com)
[![SQLite](https://img.shields.io/badge/SQLite-1.55M_Rows-003B57?style=flat-square&logo=sqlite&logoColor=white)](https://sqlite.org)
[![React](https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react&logoColor=black)](https://react.dev)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.9-3178C6?style=flat-square&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Docker](https://img.shields.io/badge/Docker-Compose_Ready-2496ED?style=flat-square&logo=docker&logoColor=white)](https://docker.com)

---

## 1. Project Overview & Problem Statement

**AURORA** is an autonomous, multi-agent business intelligence and data analytics platform built for complex relational e-commerce data. Modeled around the real **Olist Brazilian E-Commerce** dataset (1,550,922 rows across 9 relational tables), AURORA enables business stakeholders and analysts to ask questions in plain natural language and receive audit-backed SQL, statistical analysis, interactive visualizations, and executive reports.

### Why AURORA?
Traditional BI and naive LLM-to-SQL prototypes break down in production due to four core problems:
1. **Ad-Hoc SQL Bottlenecks**: Stakeholders wait on data engineering queues for routine slicing, cohorting, and anomaly checks.
2. **Hallucinated Metrics**: Unconstrained LLM chatbots invent numbers or misinterpret domain semantics.
3. **Cartesian Product Explosions**: Joining 1:M e-commerce tables (`orders` -> `order_items` and `orders` -> `order_payments`) directly without CTE pre-aggregation inflates revenue metrics.
4. **Lack of Auditability & Guardrails**: Black-box assistants execute unvalidated SQL without exposing execution plans, AST checks, or step-level latencies.

AURORA addresses these with a deterministic **6-node LangGraph workflow**, **SQLGlot AST security validation**, **read-only SQLite execution (`?mode=ro`)**, **Pandas statistical modeling**, **Recharts visualization selection**, and **session-level execution tracing**.

---

## 2. Key Features

- **Natural Language to SQL (Google Gemini)**: Translates business questions into SQLite queries grounded in live schema discovery and Olist domain rules.
- **SQLGlot AST Security Sandbox**: Parses and rejects mutations (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `TRUNCATE`) and multi-statement queries before execution.
- **Read-Only SQLite Execution (`mode=ro`)**: Connection-level read-only isolation with row limits.
- **Bounded SQL Self-Correction**: Captures SQLite syntax/schema errors and re-prompts within a bounded retry budget.
- **Empirical Pandas Analytics**: Computes descriptive statistics, Pareto group concentration, period-over-period trends, and IQR-based anomaly detection.
- **Automated Chart Selection (Recharts)**: Selects Bar, Line, Area, Pie/Donut, or KPI Metric cards based on query dimensionality and cardinality.
- **CSV & PDF Executive Exports**: Streams UTF-8 CSV data exports and ReportLab-generated executive PDF reports.
- **Full Agent Telemetry**: Logs per-node execution traces and latencies in SQLite audit tables (`analysis_sessions`, `agent_execution_traces`).

---

## 3. Technology Stack

### Backend
- **Python 3.11+** (verified on Python 3.12)
- **FastAPI & Uvicorn**: Asynchronous REST API and ASGI server
- **LangGraph & LangChain Core**: Stateful 6-node multi-agent DAG orchestration
- **Google GenAI SDK (`google-genai`)**: Gemini LLM integration (`gemini-3.5-flash-lite`)
- **SQLGlot**: SQL AST parsing and read-only security validation
- **SQLite 3, SQLAlchemy (Async) & aiosqlite**: Relational storage and session trace persistence
- **Pandas, NumPy & Scikit-Learn**: Descriptive statistics, trend/anomaly analysis, and KMeans clustering
- **ReportLab & Pillow**: Executive PDF report generation

### Frontend
- **React 19 & TypeScript 5.9**
- **Vite 8.3**: Frontend build tool and dev proxy
- **Recharts**: Interactive responsive charts
- **Lucide React**: UI iconography

### Infrastructure & Testing
- **Docker & Docker Compose** (Backend + Nginx-served Frontend)
- **Pytest & pytest-asyncio**: Automated backend test suite

---

## 4. System Architecture

```mermaid
flowchart TD
    User([User Question in React UI]) -->|POST /api/v1/agents/run| API[FastAPI Gateway]

    subgraph LangGraph_Pipeline [AURORA 6-Node LangGraph StateGraph]
        API --> Start([START])
        Start --> Planner[1. Planner Agent]
        Planner -->|Schema Context & Plan| SQLAgent[2. SQL Agent]
        SQLAgent -->|SQLGlot AST Check| Validator{Valid Read-Only SQL?}
        Validator -- No / Retry Budget --> Correction[Bounded Self-Correction]
        Correction --> Validator
        Validator -- Yes --> ReadOnlyDB[(SQLite aurora.db mode=ro)]
        ReadOnlyDB -->|Rows & Columns| Analyst[3. Analyst Agent - Pandas]
        Analyst -->|Stats, Trends & Anomalies| InsightGen[4. Insight Generator - Gemini]
        InsightGen -->|Executive Insights| Viz[5. Visualization Agent]
        Viz -->|Recharts Spec| Reporter[6. Reporter Agent]
        Reporter --> EndNode([END])
    end

    Reporter -->|Audit Traces| SQLiteAudit[(SQLite Session Traces)]
    Reporter -->|InsightResponse JSON| ReactUI[React 19 Dashboard]
    ReactUI --> Charts[Recharts Visualizations]
    ReactUI --> SQLView[SQL & AST Audit Viewer]
    ReactUI --> Exports[CSV & PDF Exports]
```

---

## 5. Six-Node LangGraph Agentic Workflow

| Node | Role | Responsibility |
| :--- | :--- | :--- |
| **1. Planner (`planner`)** | Analytical Architect | Extracts query intent, loads live schema metadata and Olist business rules, and creates a structured analytical plan. |
| **2. SQL Agent (`sql_agent`)** | Database Engineer | Generates SQLite SQL via Gemini, enforces CTE pre-aggregation to prevent Cartesian joins, validates AST safety with SQLGlot, executes on `mode=ro` SQLite, and performs bounded self-correction on errors. |
| **3. Analyst (`analyst`)** | Quantitative Analyst | Runs Pandas profiling: totals, means, medians, IQR, Pareto contributor concentration, period-over-period growth, and anomaly detection. |
| **4. Insight Generator (`insight_generator`)** | Strategy Executive | Synthesizes a direct answer, 3–5 data-backed insights, operational implications, and suggested follow-up questions using Gemini. |
| **5. Visualization (`visualization`)** | Information Designer | Evaluates result shape and column types to emit a Recharts specification (`bar`, `line`, `area`, `pie`, or `kpi`). |
| **6. Reporter (`reporter`)** | Communications Lead | Assembles the final `InsightResponse` payload, Markdown summary report, node-level timing telemetry, and persists audit traces. |

---

## 6. Dataset Description & Initialization

AURORA is built around the **Olist Brazilian E-Commerce Public Dataset** (9 relational tables, **1,550,922 total records**):

| Table Name | Row Count | Scope |
| :--- | :--- | :--- |
| `orders` | 99,441 | Order lifecycle timestamps and statuses |
| `order_items` | 112,650 | Line-item prices, freight values, product & seller links |
| `order_payments` | 103,886 | Payment methods, installments, and payment values |
| `order_reviews` | 99,224 | Customer review scores (1–5) and comments |
| `products` | 32,951 | Product catalog, categories, dimensions, weight |
| `customers` | 99,441 | Customer IDs, cities, and Brazilian states |
| `sellers` | 3,095 | Merchant locations and postal prefixes |
| `geolocation` | 1,000,163 | Postal prefix latitude/longitude coordinates |
| `product_category_name_translation` | 71 | Portuguese-to-English product category mapping |

### Obtaining the Dataset & Initializing `aurora.db`
Large CSV files and generated SQLite databases are excluded from version control. To set up the full dataset locally:

1. **Download the dataset** from Kaggle: [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce).
2. **Extract all 9 CSV files** into `backend/data/olist/`:
   - `olist_customers_dataset.csv`
   - `olist_geolocation_dataset.csv`
   - `olist_order_items_dataset.csv`
   - `olist_order_payments_dataset.csv`
   - `olist_order_reviews_dataset.csv`
   - `olist_orders_dataset.csv`
   - `olist_products_dataset.csv`
   - `olist_sellers_dataset.csv`
   - `product_category_name_translation.csv`
3. **Run the ingestion script** from the repository root (with the backend virtual environment activated):
   ```bash
   python backend/scripts/run_ingestion.py
   ```
   This ingests all 9 CSVs into `backend/aurora.db` and runs automatic schema and foreign-key discovery.

> **Note**: A lightweight `backend/data/olist/sample_orders.csv` (50 rows) is included in the repository for quick smoke tests without downloading the full dataset.

---

## 7. Installation & Setup

### Prerequisites
- Python 3.11+
- Node.js 18+ and npm
- (Optional) Docker & Docker Compose
- A Google Gemini API Key from [Google AI Studio](https://aistudio.google.com/)

### 1. Clone the Repository
```bash
git clone <your-github-repo-url>
cd Aurora
```

### 2. Backend Setup
```bash
cd backend
python -m venv .venv

# Windows
.venv\Scripts\activate
# Linux/macOS
source .venv/bin/activate

pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Frontend Setup
```bash
cd ../frontend
npm install
```

### 4. Run Locally
**Terminal 1 — Backend (FastAPI):**
```bash
cd backend
.venv\Scripts\activate  # or source .venv/bin/activate
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
- API Base: `http://127.0.0.1:8000`
- Swagger UI: `http://127.0.0.1:8000/api/v1/docs`

**Terminal 2 — Frontend (React + Vite):**
```bash
cd frontend
npm run dev
```
- Web UI: `http://localhost:5173`

### 5. Run with Docker Compose (Optional)
```bash
docker-compose up --build
```
- Frontend UI: `http://localhost:3000`
- Backend API: `http://localhost:8000`

---

## 8. Environment Variable Configuration

Copy the example environment files and populate your local secrets (never commit `.env` files):

```bash
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
```

### Backend (`backend/.env`)
| Variable | Description | Example / Default |
| :--- | :--- | :--- |
| `PROJECT_NAME` | Application title | `AURORA` |
| `VERSION` | API version | `0.1.0` |
| `ENVIRONMENT` | Runtime environment (`development` / `production`) | `development` |
| `DEBUG` | Enable debug logging | `true` |
| `BACKEND_CORS_ORIGINS` | Comma-separated allowed CORS origins | `http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000` |
| `DATABASE_URL` | Async SQLAlchemy SQLite connection string | `sqlite+aiosqlite:///./aurora.db` |
| `GEMINI_API_KEY` | Google Gemini API key (backend-only) | `your_gemini_api_key_here` |
| `GEMINI_MODEL` | Gemini model identifier | `gemini-3.5-flash-lite` |

### Frontend (`frontend/.env`)
| Variable | Description | Example / Default |
| :--- | :--- | :--- |
| `VITE_API_BASE_URL` | FastAPI backend base URL | `http://localhost:8000/api/v1` |

---

## 9. API Documentation

Interactive OpenAPI/Swagger documentation is available at `http://127.0.0.1:8000/api/v1/docs` when the backend is running.

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/health` | System health, SQLite connectivity, dataset status, and Gemini configuration |
| `GET` | `/api/v1/health/ping` | Lightweight liveness probe |
| `POST` | `/api/v1/agents/run` | Executes the 6-node LangGraph multi-agent pipeline |
| `GET` | `/api/v1/agents/sessions` | Lists historical analysis sessions and agent execution traces |
| `POST` | `/api/v1/sql/ask` | Natural-language Text-to-SQL generation and read-only execution |
| `POST` | `/api/v1/sql/validate` | SQLGlot AST security validation check |
| `GET` | `/api/v1/sql/suggested-questions` | Returns curated analytical benchmark questions |
| `POST` | `/api/v1/analysis/insights` | Generates Pandas statistics, Recharts config, and Gemini insights |
| `POST` | `/api/v1/analysis/visualization` | Returns structured Recharts visualization config |
| `POST` | `/api/v1/analysis/export/csv` | Downloads query results as UTF-8 CSV |
| `POST` | `/api/v1/analysis/export/pdf` | Downloads an executive PDF report |
| `GET` | `/api/v1/dataset/tables` | Lists database tables with row and column counts |
| `GET` | `/api/v1/dataset/schema` | Returns discovered tables, columns, primary keys, and relationships |
| `GET` | `/api/v1/dataset/preview/{table}` | Paginated table preview with search filtering |

---

## 10. Example Analytical Questions

- *"What are the top 10 product categories by total merchandise revenue?"*
- *"Show the monthly order volume and gross payment value trend across 2017 and 2018."*
- *"Which Brazilian states generate the highest revenue and average order value?"*
- *"How do customer review scores vary across product categories?"*
- *"Are there any unusual spikes or anomalies in daily order volume?"*
- *"What is the breakdown of payment methods by transaction count and total payment value?"*

---

## 11. Application Views & Screenshots

No static screenshots are bundled in this repository. Running the frontend locally provides four main views:
- **Ask Data**: Natural-language query workspace with live 6-node pipeline status, interactive Recharts visualization, SQL viewer, and CSV/PDF export.
- **Agent Workflow**: Inspects historical `analysis_sessions` and step-by-step `agent_execution_traces`.
- **Analytics Dashboard**: Operational KPIs, revenue distributions, and customer segmentation overview.
- **Dataset Explorer**: Interactive schema browser and paginated row preview across all 9 Olist tables.

---

## 12. Testing Results

Verified on the current codebase:

- **Backend Test Suite (`pytest tests/ -v`)**:
  - **35 passed** across 7 test modules (`test_agent_graph.py`, `test_analysis_service.py`, `test_dataset.py`, `test_dataset_endpoints.py`, `test_health.py`, `test_sql_agent.py`, `test_visualizations_and_reports.py`).
  - Covers LangGraph multi-agent pipeline execution, SQLGlot AST security blocking, read-only SQLite execution, Pandas statistical profiling, chart selection, CSV/PDF export, and dataset discovery endpoints.
- **Frontend Production Build (`cd frontend && npm run build`)**:
  - `tsc -b && vite build` **succeeded** cleanly, producing the production bundle in `frontend/dist/`.

---

## 13. Limitations & Future Enhancements

### Current Limitations
- **Single-Node SQLite Storage**: `aurora.db` is optimized for local single-node analytical workloads rather than distributed multi-terabyte OLAP warehouses.
- **External LLM Dependency**: Live natural-language SQL generation and insight synthesis require a valid `GEMINI_API_KEY` and network access to Google Gemini.
- **Local Dataset Setup**: Because the full Olist CSVs (~120+ MB) and `aurora.db` (~179 MB) are excluded from Git, users must download the dataset from Kaggle and run `run_ingestion.py` locally.
- **No Multi-Tenant Auth**: The current release does not enforce user authentication or role-based access control.

### Future Enhancements
- Add adapters for PostgreSQL, DuckDB, and BigQuery alongside SQLite.
- Stream intermediate LangGraph node updates to the React UI via Server-Sent Events (SSE) or WebSockets.
- Add user authentication, saved dashboards, and scheduled analytical digests.

---

## 14. License & Credits

Built with Google Gemini, LangGraph, FastAPI, React, Recharts, and SQLGlot.  
Dataset: [Olist Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) on Kaggle.
