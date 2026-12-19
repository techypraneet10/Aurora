# AURORA: Automated Universal Reasoning & Orchestration for Relational Analytics
**Comprehensive System Architecture, Technical Deep-Dive & Engineering Guide**

---

## 1. System Vision, Problem Statement & Core Architecture

### 1.1 Executive Overview
Modern enterprise data warehouses and analytics stacks suffer from a fundamental gap between non-technical business stakeholders and relational data repositories. **AURORA** (**A**utomated **U**niversal **R**easoning & **O**rchestration for **R**elational **A**nalytics) bridges this gap by transforming natural language inquiries into verified analytical workflows.

AURORA addresses four critical failure modes common in naive Text-to-SQL systems:
1. **The SQL Barrier:** Non-technical executives and product managers lack SQL proficiency, resulting in slow query turnarounds and dependency on data engineering teams.
2. **Cartesian Join Fan-Out Traps:** In relational schemas (such as e-commerce datasets with one-to-many order line items and payment installments), joining `orders` directly to `order_items` *and* `order_payments` produces duplicate product prices $\times$ payment rows. This can inflate revenue calculations by $2\times$ to $4\times$. AURORA enforces strict schema-aware join paths.
3. **LLM Numerical Hallucination:** Large language models are probabilistic token predictors that struggle with exact floating-point arithmetic, percentiles, interquartile ranges, and variance calculations. AURORA delegates numerical aggregation to a deterministic Python engine (`pandas`, `numpy`, `scipy`), restricting the LLM to SQL synthesis and semantic narrative generation.
4. **Destructive Query Risks & Prompt Injection:** Malicious inputs attempting `DROP TABLE`, `ATTACH DATABASE`, or comment-based bypasses are neutralized by multi-layer defenses: AST parsing via SQLGlot, parameter sanitization, and read-only physical SQLite connection strings (`mode=ro`).

---

### 1.2 Technology Stack
* **Frontend:** React 19 SPA, TypeScript, Vite, Tailwind CSS (Pure White/Slate Enterprise Design System), Lucide React icons, Chart.js (`react-chartjs-2`), and Recharts.
* **Reverse Proxy:** Nginx Alpine reverse proxy routing all traffic through port `3000` (serving static assets and proxying `/api/v1/*` to the FastAPI backend).
* **Backend:** Python 3.11+, FastAPI (ASGI), Pydantic v2 validation models, Uvicorn worker.
* **Orchestration:** LangGraph (StateGraph) 6-Node multi-agent pipeline maintaining state across agent turns.
* **LLM Engine:** Google Gemini (`gemini-2.5-flash`) via the modern `google-genai` SDK with native asynchronous calls, prompt caching, and strict JSON structured output.
* **Relational Storage:** SQLite 3 database (`aurora.db`) storing 1,550,922 records across 9 Olist tables, plus internal audit, session, and trace tables.

---

### 1.3 End-to-End Request Lifecycle & Architectural Flowchart

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                                CLIENT / BROWSER RUNTIME                                │
│                                                                                        │
│  User Input: "Top 5 product categories by revenue in SP?"                              │
│       │                                                                                │
│       ▼                                                                                │
│  [AskDataPage.tsx] ─── Cache Hit (aurora_query_history) ──► Instant Zero-Latency Render│
│       │ (Cache Miss)                                                                   │
│       ▼                                                                                │
│  [services/api.ts] (POST /api/v1/agents/run)                                           │
└───────┬────────────────────────────────────────────────────────────────────────────────┘
        │ HTTP REST Payload: { question, dataset_name, max_rows }
        ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                              NGINX REVERSE PROXY (:3000)                               │
│                                                                                        │
│  location /api/v1/ ──► proxy_pass http://aurora-backend:8000                           │
│  location /        ──► try_files $uri /index.html (React 19 SPA)                      │
└───────┬────────────────────────────────────────────────────────────────────────────────┘
        │ Forwarded Request
        ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                               FASTAPI ASGI BACKEND (:8000)                             │
│                                                                                        │
│  [backend/app/main.py] ── CORS Middleware (allow_origins: localhost, trycloudflare)   │
│       │                                                                                │
│       ▼                                                                                │
│  [api/v1/endpoints/agents.py] (Dependency Injection: schema_service, db_path)          │
│       │                                                                                │
│       ▼                                                                                │
│  [graph/workflow.py] ──► Compiles & Invocates LangGraph StateGraph                     │
│                                                                                        │
│  ┌──────────────────────────────────────────────────────────────────────────────────┐  │
│  │                    LANGGRAPH 6-NODE MULTI-AGENT STATEGRAPH                       │  │
│  │                                                                                  │  │
│  │  1. [planner_node]                                                               │  │
│  │     - Evaluates intent, schema tables needed, required aggregations.             │  │
│  │     │                                                                            │  │
│  │     ▼                                                                            │  │
│  │  2. [sql_agent_node]                                                             │  │
│  │     - Generates SQLite query via Gemini API.                                     │  │
│  │     - Guardrail: Catches timeouts / API errors ──► Deterministic Template Fallback│  │
│  │     - AST Security Validation (SQLGlot): Blocks non-SELECT, PRAGMA, injections.  │  │
│  │     - Self-Correction Loop: Up to 2 retries on SQLite execution errors.          │  │
│  │     - Executes via `file:/app/aurora.db?mode=ro` (1.55M rows).                   │  │
│  │     │                                                                            │  │
│  │     ▼                                                                            │  │
│  │  3. [analyst_node]                                                               │  │
│  │     - Deterministic Pandas computation: Summary stats, IQR outliers, Pareto,     │  │
│  │     - Growth rates, distributions. Zero LLM math hallucination.                 │  │
│  │     │                                                                            │  │
│  │     ▼                                                                            │  │
│  │  4. [insight_generator_node]                                                     │  │
│  │     - Gemini synthesizes bulleted executive insights, anomalies, and actions.   │  │
│  │     │                                                                            │  │
│  │     ▼                                                                            │  │
│  │  5. [visualization_node]                                                         │  │
│  │     - Selects optimal chart type (bar, line, donut, scatter, kpi).              │  │
│  │     - Formats Chart.js / Recharts payloads with verified entity labels.         │  │
│  │     │                                                                            │  │
│  │     ▼                                                                            │  │
│  │  6. [reporter_node]                                                              │  │
│  │     - Compiles executive summary, exports artifacts (ReportLab PDF / CSV).       │  │
│  │     - Commits session audit records to SQLite `agent_execution_traces`.          │  │
│  └──────────────────────────────────────────────────────────────────────────────────┘  │
└───────┬────────────────────────────────────────────────────────────────────────────────┘
        │ Complete AgentRunResponse JSON Payload
        ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                              FRONTEND INTERACTIVE VIEW                                 │
│                                                                                        │
│  - [AuroraChartViewer.tsx]: Interactive Bar / Donut / Line charts with Tooltips        │
│  - [StatCard.tsx]: Key performance indicator cards (Total Revenue, Avg Order Value)    │
│  - [entityFormatter.ts]: Formats state codes ("São Paulo (SP)") and clean titles       │
│  - Executive Markdown Findings, SQL Inspector Drawer, and PDF/CSV Export               │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Database & Data Engineering (`aurora.db` & Ingestion)

### 2.1 The Olist Brazilian E-Commerce Relational Dataset
AURORA’s primary dataset is an enterprise-grade relational database composed of **1,550,922 records** imported from the Olist Brazilian E-Commerce dataset. It captures end-to-end marketplace operations from 2016 through 2018 across Brazilian states.

```
                    ┌───────────────────────────┐
                    │        geolocation        │
                    │      (1,000,163 rows)     │
                    │ PK: geolocation_zip_code_…│
                    └─────────────┬─────────────┘
                                  │ (zip match)
          ┌───────────────────────┴───────────────────────┐
          │                                               │
          ▼                                               ▼
┌──────────────────┐                            ┌──────────────────┐
│    customers     │                            │     sellers      │
│  (99,441 rows)   │                            │   (3,095 rows)   │
│ PK: customer_id  │                            │  PK: seller_id   │
└────────┬─────────┘                            └────────┬─────────┘
         │                                               │
         │ 1:N                                           │ 1:N
         ▼                                               │
┌──────────────────┐                            ┌────────┴─────────┐
│      orders      │                            │     products     │
│  (99,441 rows)   │                            │  (32,951 rows)   │
│  PK: order_id    │                            │  PK: product_id  │
└────────┬─────────┘                            └────────┬─────────┘
         │                                               │
         ├───────────────────────┬───────────────────────┤
         │ 1:N                   │ 1:N                   │ 1:N
         ▼                       ▼                       ▼
┌──────────────────┐    ┌──────────────────┐    ┌──────────────────┐
│  order_payments  │    │  order_reviews   │    │   order_items    │
│ (103,886 rows)   │    │  (99,224 rows)   │    │  (112,650 rows)  │
│ FK: order_id     │    │ FK: order_id     │    │ FK: order_id     │
└──────────────────┘    └──────────────────┘    │ FK: product_id   │
                                                │ FK: seller_id    │
                                                └──────────────────┘
                                                         │
                                                         ▼
                                                ┌──────────────────┐
                                                │ category_trans   │
                                                │    (71 rows)     │
                                                │ PK: cat_name_pt  │
                                                └──────────────────┘
```

#### Detailed Table Specifications

| Table Name | Verified Rows | Primary Key | Foreign Keys | Key Analytical Columns |
| :--- | :--- | :--- | :--- | :--- |
| `orders` | **99,441** | `order_id` | `customer_id` $\rightarrow$ `customers` | `order_status`, `order_purchase_timestamp`, `order_delivered_customer_date` |
| `order_items` | **112,650** | `(order_id, order_item_id)` | `order_id` $\rightarrow$ `orders`<br>`product_id` $\rightarrow$ `products`<br>`seller_id` $\rightarrow$ `sellers` | `price`, `freight_value`, `shipping_limit_date` |
| `customers` | **99,441** | `customer_id` | *(None)* | `customer_unique_id`, `customer_zip_code_prefix`, `customer_city`, `customer_state` |
| `order_payments` | **103,886** | `(order_id, payment_sequential)` | `order_id` $\rightarrow$ `orders` | `payment_type`, `payment_installments`, `payment_value` |
| `order_reviews` | **99,224** | `review_id` | `order_id` $\rightarrow$ `orders` | `review_score`, `review_creation_date`, `review_answer_timestamp` |
| `products` | **32,951** | `product_id` | `product_category_name` $\rightarrow$ `product_category_name_translation` | `product_category_name`, `product_weight_g`, `product_photos_qty` |
| `sellers` | **3,095** | `seller_id` | *(None)* | `seller_zip_code_prefix`, `seller_city`, `seller_state` |
| `geolocation` | **1,000,163** | *(Composite)* | *(None)* | `geolocation_zip_code_prefix`, `geolocation_lat`, `geolocation_lng`, `geolocation_city`, `geolocation_state` |
| `product_category_name_translation`| **71** | `product_category_name` | *(None)* | `product_category_name`, `product_category_name_english` |

---

### 2.2 Data Ingestion & Schema Registration Pipeline
* **Ingestion Script:** `backend/app/scripts/olist_ingestion.py`
  Reads raw CSV files from the dataset directory, creates indexed relational tables, standardizes timestamps into ISO-8601 strings (`YYYY-MM-DD HH:MM:SS`), and applies B-Tree indices across all foreign keys:
  ```sql
  CREATE INDEX IF NOT EXISTS idx_orders_customer ON orders(customer_id);
  CREATE INDEX IF NOT EXISTS idx_order_items_order ON order_items(order_id);
  CREATE INDEX IF NOT EXISTS idx_order_items_product ON order_items(product_id);
  CREATE INDEX IF NOT EXISTS idx_order_payments_order ON order_payments(order_id);
  CREATE INDEX IF NOT EXISTS idx_customers_state ON customers(customer_state);
  CREATE INDEX IF NOT EXISTS idx_products_category ON products(product_category_name);
  ```
* **Schema Metadata Service:** `backend/app/services/schema_service.py`
  Inspects SQLite internal catalogs (`PRAGMA table_info`, `PRAGMA foreign_key_list`) dynamically, generating cached markdown schema definitions injected directly into Gemini’s system prompts.

---

### 2.3 Session Persistence, Tracing & Audit Tables
AURORA maintains 3 internal SQLite tables within `aurora.db` for lineage tracking, session management, and audit verification:
1. `analysis_sessions`: Tracks user sessions, unique queries, timestamps, response latency, and execution statuses.
2. `agent_execution_traces`: Granular audit log of each LangGraph node invocation, recording start time, duration, token usage, intermediate state, and errors.
3. `dataset_registry`: Metadata registry listing available analytical databases, descriptions, active row counts, and storage locations.

---

## 3. Backend API & Configuration Layer (`backend/app/`)

### 3.1 Application Entry Point & Security Configuration
* **Core Application:** `backend/app/main.py`
  Bootstraps the FastAPI ASGI server with a structured `lifespan` handler that validates SQLite connectivity, confirms database indices, and checks Gemini API connectivity.
* **Configuration:** `backend/app/config.py`
  Uses `pydantic-settings` to manage environment configuration with strict typing:
  * `GEMINI_API_KEY`: Google Gemini authentication token.
  * `DATABASE_PATH`: Absolute path to `aurora.db`.
  * `CORS_ORIGINS`: Configured to accept `http://localhost:3000`, `http://127.0.0.1:3000`, and regex matching `^https://.*\.trycloudflare\.com$` for external sharing via Cloudflare Quick Tunnels.

---

### 3.2 Endpoint Routers (`backend/app/api/v1/endpoints/`)

#### 1. Agent Multi-Agent Orchestration: `agents.py`
* **`POST /api/v1/agents/run`**: Accepts `{ question, dataset_name, max_rows }`, invokes the compiled LangGraph workflow, records node execution metrics, and returns the full `AgentRunResponse` (including SQL, data rows, charts, narrative insights, and traces).
* **`GET /api/v1/agents/traces/{session_id}`**: Retrieves chronological execution traces and node runtimes for a given session.

#### 2. SQL Execution & Schema Exploration: `sql.py`
* **`POST /api/v1/sql/execute`**: Executes an arbitrary user-submitted SQL query through the `SQLValidator` and `SQLExecutor` read-only sandbox.
* **`GET /api/v1/sql/schema`**: Returns the complete structural schema (tables, column types, foreign keys) of the database.
* **`POST /api/v1/sql/validate`**: Performs AST validation on candidate queries without executing them, reporting syntax or safety violations.

#### 3. Advanced Analysis & Statistical Inference: `analysis.py`
* **`POST /api/v1/analysis/correlations`**: Computes Pearson and Spearman correlation matrices across numeric features for a selected table.
* **`POST /api/v1/analysis/distribution`**: Returns histogram bins, skewness, and kurtosis for specified columns.
* **`POST /api/v1/analysis/cluster`**: Runs Scikit-Learn KMeans clustering (e.g. RFM customer segmentation) and returns cluster centroids with silhouette scores.

#### 4. Dashboard Analytics & High-Level KPIs: `analytics.py`
* **`GET /api/v1/analytics/dashboard`**: Pre-aggregates core marketplace KPIs (Total Orders, Total Revenue, Average Order Value, Average Review Score, Top Categories, Geographic Density) for instant loading on the primary dashboard.

#### 5. Dataset Management & Metadata: `dataset.py`
* **`GET /api/v1/dataset/list`**: Returns all registered datasets with table counts and file sizes.
* **`GET /api/v1/dataset/preview/{table_name}`**: Returns the first 100 sample rows and schema types for a selected table.

#### 6. System Health & Infrastructure Readiness: `health.py`
* **`GET /api/v1/health`**: Deep healthcheck probing SQLite read-only access, database row count checks, Gemini API availability, and memory utilization.

---

## 4. The 6-Node LangGraph Multi-Agent Pipeline (`backend/app/graph/` & `agents/`)

### 4.1 State Management: `AuroraAgentState`
Defined in `backend/app/agents/state.py`, this `TypedDict` acts as the shared memory canvas passed sequentially across all nodes:

```python
class AuroraAgentState(TypedDict):
    user_question: str
    dataset_name: str
    max_rows: int
    plan: Optional[str]
    generated_sql: Optional[str]
    sql_data: Optional[List[Dict[str, Any]]]
    statistical_summary: Optional[Dict[str, Any]]
    structured_insights: Optional[Dict[str, Any]]
    visualization_plan: Optional[Dict[str, Any]]
    chart_config: Optional[Dict[str, Any]]
    final_response: Optional[str]
    traces: List[Dict[str, Any]]
    errors: List[str]
    retry_count: int
```

---

### 4.2 Workflow Wiring & Execution Topology
Constructed in `backend/app/graph/workflow.py`, the pipeline registers nodes and compiles the state graph:

```python
workflow = StateGraph(AuroraAgentState)
workflow.add_node("planner", planner_node)
workflow.add_node("sql_agent", sql_agent_node)
workflow.add_node("analyst", analyst_node)
workflow.add_node("insight_generator", insight_generator_node)
workflow.add_node("visualization", visualization_node)
workflow.add_node("reporter", reporter_node)

workflow.set_entry_point("planner")
workflow.add_edge("planner", "sql_agent")
workflow.add_edge("sql_agent", "analyst")
workflow.add_edge("analyst", "insight_generator")
workflow.add_edge("insight_generator", "visualization")
workflow.add_edge("visualization", "reporter")
workflow.add_edge("reporter", END)
```

---

### 4.3 Node Specifications & Responsibilities

```
[User Question]
       │
       ▼
┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│   Planner    │ ──► │  SQL Agent   │ ──► │   Analyst    │
│ (Goal & Keys)│     │(Gemini + AST)│     │ (Pandas/IQR) │
└──────────────┘     └──────────────┘     └──────────────┘
                                                 │
       ┌─────────────────────────────────────────┘
       ▼
┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│   Insight    │ ──► │Visualization │ ──► │   Reporter   │ ──► [Final Response]
│  Generator   │     │ (Chart.js)   │     │ (PDF & Audit)│
└──────────────┘     └──────────────┘     └──────────────┘
```

#### Node 1: Planner (`planner_node`)
* **Input:** `user_question`, schema context.
* **Mechanism:** Deconstructs user intent, identifies target entities (e.g. states, categories, dates), extracts filtering criteria, and builds a query plan outlining required tables, join keys, and aggregations.
* **Output:** Updates `state["plan"]`.

#### Node 2: SQL Agent (`sql_agent_node`)
* **Input:** `plan`, `user_question`, schema definition.
* **Mechanism:** Invokes `SQLAgent.ask()` to generate a clean SQLite query. It validates the query against SQLGlot AST rules, executes it against `aurora.db` with `mode=ro`, and uses a **2-attempt self-correction loop** if syntax errors occur. If network timeouts or API quotas are exceeded, it triggers **deterministic SQL template fallbacks**.
* **Output:** Updates `state["generated_sql"]` and `state["sql_data"]`.

#### Node 3: Data Analyst (`analyst_node`)
* **Input:** `sql_data`.
* **Mechanism:** Converts raw rows into a Pandas DataFrame. It calculates deterministic descriptive statistics: mean, median, standard deviation, interquartile range (IQR), upper/lower outlier fences, Pareto distribution (top-3 share %), and period-over-period growth rates.
* **Output:** Updates `state["statistical_summary"]`.

#### Node 4: Insight Generator (`insight_generator_node`)
* **Input:** `statistical_summary`, `sql_data`, `user_question`.
* **Mechanism:** Passes verified statistical facts to Gemini with instructions to write an executive analysis. This includes primary findings, observed anomalies, and actionable recommendations—without generating raw numbers from scratch.
* **Output:** Updates `state["structured_insights"]`.

#### Node 5: Visualization Specialist (`visualization_node`)
* **Input:** `sql_data`, `statistical_summary`, `plan`.
* **Mechanism:** Selects the most appropriate chart type (`bar`, `line`, `donut`, `scatter`, or `kpi`) based on data dimensions. It formats categorical labels using `entityFormatter` rules and structures the payload for frontend Chart.js and Recharts components.
* **Output:** Updates `state["chart_config"]` and `state["visualization_plan"]`.

#### Node 6: Executive Reporter (`reporter_node`)
* **Input:** All state fields.
* **Mechanism:** Compiles the complete Markdown report, generates base64-encoded PDF and CSV export links via `report_export_service.py`, records node runtimes, and writes audit logs to `agent_execution_traces`.
* **Output:** Updates `state["final_response"]` and `state["traces"]`.

---

## 5. Core Backend Engines, Guardrails & Fallbacks (`backend/app/services/`)

### 5.1 SQL Agent & Resilience Layer: `sql_agent.py`
* **Prompt Caching:** Schema definitions and join rules are marked with cache headers, significantly reducing token usage and latency on Gemini API calls.
* **10 Deterministic Fallback Templates:**
  To guarantee reliable demos and prevent blank UI screens during external network drops or API timeouts, `sql_agent.py` includes pre-verified SQL templates covering standard marketplace questions:
  1. Top product categories by revenue
  2. Top customer states by order volume
  3. Total orders and gross merchandise value (GMV)
  4. Order cancellation and delivery success rates
  5. Average review score by category
  6. Payment methods breakdown (credit card, boleto, voucher, debit)
  7. Average freight cost by state
  8. Monthly order trends and seasonality
  9. Top seller states by shipping volume
  10. Delivery time vs. review score correlations
* **Self-Correction Engine:** If SQLite raises an `OperationalError` (e.g. unknown column, syntax error), the agent passes the failed query and exact SQLite error back to Gemini for self-correction (up to 2 iterations).

---

### 5.2 Gemini Async Client: `gemini_client.py`
* Uses the modern Google GenAI SDK (`google-genai`).
* Executes queries using native asynchronous calls: `await client.aio.models.generate_content(...)`.
* Implements a **15-second per-request timeout** with exponential backoff (`1s`, `2s`) across 3 retries, ensuring transient network delays resolve quickly without long hangs.
* Detailed error logging captures `f"{type(e).__name__}: {repr(e)}"`, avoiding empty error strings.

---

### 5.3 AST Validator & Read-Only Sandbox
* **AST Validation:** `backend/app/services/sql_validator.py`
  Uses SQLGlot to parse queries into an Abstract Syntax Tree (AST). Rejects any statement that:
  * Is not a pure `exp.Select` statement.
  * Contains destructive commands (`DROP`, `DELETE`, `UPDATE`, `ALTER`, `TRUNCATE`, `INSERT`).
  * Attempts to invoke SQLite administrative functions (`PRAGMA`, `ATTACH`, `DETACH`, `VACUUM`).
  * Appends multiple statements via semicolons.
* **Sandboxed Execution:** `backend/app/services/sql_executor.py`
  Connects using URI query flags: `file:/app/aurora.db?mode=ro`. Even if a query bypasses AST validation, the SQLite storage engine physically rejects write operations with an `attempt to write a readonly database` error. Execution is capped at a strict 5-second query timeout.

---

### 5.4 Statistical Engine: `pandas_analysis_service.py`
Processes query results in Python to extract deterministic descriptive metrics:
$$\mu = \frac{1}{N}\sum_{i=1}^N x_i, \quad \sigma = \sqrt{\frac{1}{N-1}\sum_{i=1}^N (x_i - \bar{x})^2}$$
* **Outlier Detection:** Uses Tukey's Interquartile Range fences:
  $$\text{IQR} = Q_3 - Q_1, \quad \text{Lower} = Q_1 - 1.5 \times \text{IQR}, \quad \text{Upper} = Q_3 + 1.5 \times \text{IQR}$$
* **Pareto Analysis:** Calculates the cumulative share of the top 20% of contributors to identify revenue concentration risks.

---

### 5.5 ReportLab Exporter: `report_export_service.py`
Compiles reports directly into downloadable documents:
* **PDF Engine:** Uses ReportLab to generate enterprise-styled PDF briefs with cover headers, statistical tables, key findings, and embedded chart figures.
* **CSV Engine:** Streams query rows with properly formatted headers and sanitized text fields.

---

## 6. Frontend Architecture, Light-Mode UI & UX Features (`frontend/src/`)

### 6.1 Component Hierarchy & Design System
AURORA uses an **Enterprise White & Slate Light-Mode** design system defined in `frontend/src/index.css`. Dark container backgrounds have been replaced with a clean slate palette:
* **Background Canvas:** `#FFFFFF` and `#F8FAFC`
* **Card & Drawer Surfaces:** `#FFFFFF` with `#E2E8F0` borders
* **Primary Text:** `#0F172A` (Slate 900)
* **Secondary Text:** `#64748B` (Slate 500)
* **Accent & Focus Borders:** `#2563EB` (Blue 600) with `#EFF6FF` subtle fills

```
[App.tsx]
   │
   ├── [Sidebar.tsx] (Navigation, active route highlights, collapse state)
   ├── [Header.tsx] (Workspace status, active database badge, health indicator)
   │
   └── Main View Container (React Router v6)
         ├── /dashboard        ──► [Dashboard.tsx]
         ├── /ask-data         ──► [AskDataPage.tsx]
         ├── /agent-workflow   ──► [AgentWorkflow.tsx]
         ├── /analytics        ──► [AnalyticsPage.tsx]
         ├── /dataset-explorer ──► [DatasetExplorer.tsx]
         └── /settings         ──► [SettingsPage.tsx]
```

---

### 6.2 Application Pages

#### 1. Executive Dashboard: `Dashboard.tsx`
Displays overall marketplace performance, including total revenue, order count, average review score, top-performing product categories, and geographic distribution across Brazilian states.

#### 2. Conversational Analytics: `AskDataPage.tsx`
The primary natural language query interface. Includes:
* **Prompt Input:** Auto-suggests common questions and includes quick-filter tags.
* **Interactive Chart Viewer:** Renders Bar, Line, or Donut visualizations with toggleable log scales.
* **KPI Metric Cards:** Displays summary statistics (top contributors, averages, totals) using `StatCard.tsx`.
* **Search History Drawer:** Slide-over panel backed by `localStorage` (`aurora_query_history`) storing up to 25 recent queries for zero-latency retrieval.
* **Deduplicated Recent Chips:** Automatically normalizes questions to prevent duplicate suggestions in the interface.
* **SQL Inspection Drawer:** Code viewer with syntax highlighting and a one-click copy button.
* **Export Actions:** Download current findings as PDF or CSV.

#### 3. Agent Workflow Visualizer: `AgentWorkflow.tsx`
Real-time visual tracker for the 6-Node LangGraph pipeline. Shows node execution states (idle, active, complete, error), runtimes in milliseconds, token usage, and intermediate state payloads.

#### 4. Advanced Analytics Hub: `AnalyticsPage.tsx`
Deep analytical tooling:
* Correlation matrix heatmaps across order dimensions.
* Feature distributions with skewness/kurtosis readouts.
* KMeans customer segmentation with interactive scatter plots.

#### 5. Relational Dataset Explorer: `DatasetExplorer.tsx`
Database browser that inspects tables, column data types, foreign key relationships, and table row counts, with paginated sample views of raw data.

#### 6. System Settings: `SettingsPage.tsx`
Configuration manager for Gemini API keys, model parameters (`temperature`, `top_p`), database paths, and connection diagnostics.

---

### 6.3 Verified Label Formatting Engine: `entityFormatter.ts`
To ensure clean data presentation, `entityFormatter.ts` translates raw database codes into human-readable labels:
* **Brazilian State Codes (27 UFs):** Converts abbreviations into full names with code badges:
  * `SP` $\rightarrow$ `"São Paulo (SP)"`
  * `RJ` $\rightarrow$ `"Rio de Janeiro (RJ)"`
  * `MG` $\rightarrow$ `"Minas Gerais (MG)"`
  * `RS` $\rightarrow$ `"Rio Grande do Sul (RS)"`
  * `BA` $\rightarrow$ `"Bahia (BA)"`
* **Column-Context Aware:** State expansions only trigger when column metadata indicates a region or state field (e.g. `customer_state`, `seller_state`), preventing false positives on general 2-letter codes.
* **Title Case Standardization:** Converts snake_case strings into clean titles (e.g. `health_beauty` $\rightarrow$ `"Health & Beauty"`, `credit_card` $\rightarrow$ `"Credit Card"`).

---

## 7. Testing, Verification & Production Deployment

### 7.1 Automated Pytest Test Suite
The backend is covered by comprehensive unit, integration, and security tests in `backend/tests/`:

```
============================= test session starts =============================
platform win32 -- Python 3.11.9, pytest-8.3.4
collected 27 items

tests/test_analysis.py ......                                            [ 22%]
tests/test_api.py .........                                              [ 55%]
tests/test_graph.py ...                                                  [ 66%]
tests/test_sql_agent.py .........                                        [100%]

============================= 27 passed in 10.44s =============================
```

#### Test Suite Breakdown
1. **`test_sql_agent.py`:**
   * Validates SQL generation for aggregations, multi-table joins, and temporal groupings.
   * Tests SQLGlot AST validation by asserting that injection attempts (`DROP TABLE`, `UPDATE`, `-- comment bypasses`) are caught and blocked.
   * Verifies self-correction mechanisms when handling simulated SQL syntax errors.
   * Tests all 10 fallback query templates to verify execution validity against `aurora.db`.
2. **`test_analysis.py`:**
   * Tests descriptive statistical calculations, IQR outlier identification, and Pareto share calculations.
   * Confirms numerical stability on empty or single-row query results.
3. **`test_graph.py`:**
   * Validates state transitions across the 6 nodes in `workflow.py`.
   * Verifies trace logging, error propagation, and state immutability.
4. **`test_api.py`:**
   * Runs integration tests against `/api/v1/agents/run`, `/api/v1/sql/execute`, `/api/v1/analytics/dashboard`, and health check endpoints.

---

### 7.2 Containerized Docker Deployment
The application is containerized using multi-stage Docker builds defined in `docker-compose.yml`:

```yaml
version: '3.8'

services:
  aurora-backend:
    build:
      context: ./backend
      dockerfile: Dockerfile
    container_name: aurora-backend
    restart: unless-stopped
    environment:
      - GEMINI_API_KEY=${GEMINI_API_KEY}
      - DATABASE_PATH=/app/aurora.db
      - ENVIRONMENT=production
    volumes:
      - ./backend/aurora.db:/app/aurora.db:ro
    ports:
      - "8000:8000"
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/api/v1/health"]
      interval: 15s
      timeout: 5s
      retries: 3

  aurora-frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile
    container_name: aurora-frontend
    restart: unless-stopped
    ports:
      - "3000:3000"
    depends_on:
      aurora-backend:
        condition: service_healthy
```

#### Nginx Reverse Proxy Configuration: `frontend/nginx.conf`
Exposes the entire application through port `3000`, eliminating cross-origin issues:
```nginx
server {
    listen 3000;
    server_name localhost;

    location / {
        root /usr/share/nginx/html;
        index index.html;
        try_files $uri $uri/ /index.html;
    }

    location /api/v1/ {
        proxy_pass http://aurora-backend:8000/api/v1/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

---

## 8. Viva & Technical Interview Q&A Cheat Sheet

### Q1: How does AURORA prevent Cartesian join fan-out when computing revenue across orders with multiple items and payments?
**Answer:**
Joining `orders` simultaneously to `order_items` and `order_payments` produces a Cartesian product: an order with 3 items and 2 payment installments results in $3 \times 2 = 6$ join rows, artificially multiplying revenue figures.

AURORA prevents this using three techniques:
1. **Schema Join Rules in the Planner/Prompt:** The system prompt explicitly instructs the model to compute revenue strictly via `order_items.price` or `order_payments.payment_value`, never joining both within the same aggregation query.
2. **Subquery Aggregation Patterns:** When questions require both item metrics and payment breakdowns, the generated SQL aggregates each table independently in Common Table Expressions (CTEs) or subqueries before joining on `order_id`:
   ```sql
   WITH item_rev AS (
       SELECT order_id, SUM(price) AS items_total FROM order_items GROUP BY order_id
   ),
   pay_rev AS (
       SELECT order_id, SUM(payment_value) AS payments_total FROM order_payments GROUP BY order_id
   )
   SELECT o.order_id, i.items_total, p.payments_total
   FROM orders o
   JOIN item_rev i ON o.order_id = i.order_id
   JOIN pay_rev p ON o.order_id = p.order_id;
   ```
3. **AST Validation:** The SQL validator flags queries that combine multiple 1:N detail tables without proper intermediate groupings.

---

### Q2: Why use LangGraph instead of a simpler linear chain or single ReAct agent?
**Answer:**
Single ReAct loops often mix planning, SQL generation, data processing, and user-facing responses into a single LLM context window. This increases context length, inflates token costs, and makes execution harder to trace.

LangGraph solves this with a **StateGraph architecture**:
* **Explicit State Isolation:** Each node has a focused responsibility (e.g. `analyst_node` handles Python data processing; `insight_generator_node` focuses on business narratives).
* **Fault Isolation & Retries:** If SQL execution fails, the state graph can retry only the `sql_agent` node without re-running the initial `planner` node.
* **Deterministic Execution:** Computational tasks (summary statistics, IQR fences) run in standard Python code rather than inside an LLM loop, ensuring zero numerical hallucinations.
* **Auditing:** Every node transition is logged to `agent_execution_traces`, recording latency, token usage, and intermediate state for debugging.

---

### Q3: How does the system defend against SQL injection and destructive queries?
**Answer:**
AURORA implements defense-in-depth across three layers:
1. **Abstract Syntax Tree (AST) Validation (`sql_validator.py`):**
   Queries are parsed using SQLGlot. Statements must parse strictly as an instance of `sqlglot.expressions.Select`. Any statement containing write commands (`DROP`, `DELETE`, `UPDATE`, `ALTER`, `TRUNCATE`, `INSERT`), administrative commands (`PRAGMA`, `ATTACH`, `DETACH`), or chained queries separated by semicolons is rejected before reaching the database.
2. **Read-Only SQLite Connection (`sql_executor.py`):**
   Connections are opened with read-only URI flags: `file:/app/aurora.db?mode=ro`. The database engine itself rejects write attempts at the OS filesystem level.
3. **Execution Guardrails:**
   Queries run with a strict 5-second timeout and an enforced `LIMIT` clause to prevent resource exhaustion from unconstrained scans.

---

### Q4: How are LLM numerical hallucinations eliminated during reporting?
**Answer:**
LLMs are token predictors that cannot reliably perform statistical operations (such as variances, percentiles, or growth percentages) over thousands of data points.

In AURORA:
1. The LLM only generates the initial SQL query.
2. Raw data rows are loaded into a Pandas DataFrame inside `pandas_analysis_service.py`.
3. All mathematical metrics—mean, median, standard deviation, IQR outlier fences, Pareto top-share ratios, and period-over-period growth—are computed deterministically using Pandas and NumPy.
4. The verified numerical summary is passed to `insight_generator_node`. The LLM's role is restricted to translating these verified facts into an executive narrative.

---

### Q5: What fallback mechanisms exist if the Gemini API experiences network timeouts or rate limits?
**Answer:**
The system includes multiple resilience layers in `gemini_client.py` and `sql_agent.py`:
1. **Timeouts and Fast Retries:** API calls use a 15-second per-request timeout with exponential backoff (`1s`, `2s`) across 3 attempts, avoiding long hangs during intermittent issues.
2. **Deterministic SQL Templates:** If Gemini fails or times out, the input question is matched against regular expressions for 10 benchmark queries (e.g. top categories, revenue trends, review scores). If a match is found, the system uses a pre-verified SQL query instead of failing.
3. **Detailed Error Reporting:** Exception handling logs `f"{type(e).__name__}: {repr(e)}"`, avoiding empty error messages.
4. **Client-Side Cache:** Previously run queries are cached in `localStorage` on the frontend, allowing repeated questions to render instantly with zero network requests.

---

### Q6: How does the frontend handle state abbreviations and category names?
**Answer:**
Raw database values often contain cryptic codes (e.g., Brazilian UF state abbreviations like `SP`, `RJ`, or snake_case category strings like `telefonia_fixa`).

This is handled by `entityFormatter.ts`:
* It maintains a verified mapping of all 27 Brazilian federative units (`SP` $\rightarrow$ `"São Paulo (SP)"`, `MG` $\rightarrow$ `"Minas Gerais (MG)"`).
* It uses **column-context awareness**: expansions only occur when column names represent geographical fields (e.g., `customer_state`, `seller_state`), preventing false positives on general two-letter codes.
* Snake_case category and payment strings are converted to clean Title Case (`health_beauty` $\rightarrow$ `"Health & Beauty"`, `credit_card` $\rightarrow$ `"Credit Card"`).
* This formatter runs across dashboard charts, metric cards, chart tooltips, and data tables.

---

### Q7: How does AURORA support external sharing via Cloudflare Quick Tunnels?
**Answer:**
To share a local deployment with external users via Cloudflare Quick Tunnels (`cloudflared tunnel --url http://localhost:3000`):
1. **Single-Port Architecture:** Nginx serves the React frontend and proxies all `/api/v1/*` requests to FastAPI on port `8000`. The entire app is accessible through a single entry point on port `3000`.
2. **Relative Paths:** The frontend bundle uses relative API paths (`/api/v1/...`), avoiding hardcoded `localhost` references in production.
3. **CORS Regex Support:** In `backend/app/config.py`, CORS middleware is configured with:
   ```python
   allow_origin_regex = r"^https:\/\/.*\.trycloudflare\.com$"
   ```
   This ensures incoming requests from dynamic `*.trycloudflare.com` tunnel domains are accepted without origin errors.

---

### Q8: What database indices were applied to `aurora.db`, and why?
**Answer:**
The Olist dataset contains over 1.55 million records across 9 tables. Without indices, multi-table joins (e.g. joining `orders` with `customers` and `order_items`) result in full table scans that take several seconds.

During data ingestion (`olist_ingestion.py`), B-Tree indices were created across all primary join and filter keys:
* `idx_orders_customer` on `orders(customer_id)`
* `idx_order_items_order` on `order_items(order_id)`
* `idx_order_items_product` on `order_items(product_id)`
* `idx_order_payments_order` on `order_payments(order_id)`
* `idx_customers_state` on `customers(customer_state)`
* `idx_products_category` on `products(product_category_name)`

These indices reduce query times for typical multi-table joins from 1,200ms–2,500ms down to **under 40ms**.
