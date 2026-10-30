# AURORA Architecture Specification

**AURORA** (Autonomous Understanding, Reasoning, Observation and Reliable Analytics) is a research-oriented business intelligence application engineered to automate empirical data analysis, statistical modeling, and executive report synthesis.

---

## 1. High-Level System Architecture

```mermaid
graph TD
    Client[React + TypeScript + Vite SPA] -->|HTTP / JSON REST API| FastAPI[FastAPI ASGI Backend]

    subgraph Backend_Core [AURORA Backend Layer]
        FastAPI --> CORS[CORS Middleware]
        FastAPI --> API_V1[API Router /api/v1]
        API_V1 --> Health[Health & Diagnostics Endpoint]
        API_V1 --> Analytics[Analytics & Clustering Endpoint]
        API_V1 --> Agents[Autonomous Research Endpoint]

        Analytics --> PandasSvc[Pandas & Scikit-Learn Dataset Service]
        Agents --> LangGraphWorkflow[LangGraph Multi-Agent StateGraph]

        LangGraphWorkflow --> PlannerNode[Planner Agent]
        LangGraphWorkflow --> AnalystNode[Analyst Agent]
        LangGraphWorkflow --> ReporterNode[Reporter Agent]

        PlannerNode --> GeminiSvc[Google GenAI Client]
        AnalystNode --> PandasSvc
        AnalystNode --> GeminiSvc
        ReporterNode --> GeminiSvc

        Agents --> SQLiteORM[SQLAlchemy Async ORM]
    end

    subgraph Data_Layer [Data & Storage Layer]
        PandasSvc --> OlistCSV[backend/data/olist/*.csv]
        SQLiteORM --> SQLiteDB[(SQLite aurora.db)]
    end

    subgraph External_AI [External Foundation Models]
        GeminiSvc -.->|HTTPS / API Key Backend Only| GeminiAPI[Google Gemini 2.5 Flash]
    end
```

---

## 2. Multi-Agent Orchestration with LangGraph

AURORA replaces brittle single-prompt architectures with a deterministic, auditable multi-agent StateGraph:

1. **Research Planner (`planner.py`)**:
   - Ingests user query and dataset schema attributes.
   - Deconstructs questions into structured empirical hypotheses and numbered analytical steps.
   - Leverages Google Gemini if configured, or activates structured empirical protocols.
2. **Statistical Analyst (`analyst.py`)**:
   - Executes Pandas descriptive statistics, cross-attribute Pearson correlations, and Scikit-Learn KMeans clustering.
   - Operates on real numerical arrays without mock data.
   - Passes observed statistics into Gemini for causal inference and correlation analysis.
3. **Executive Reporter (`reporter.py`)**:
   - Formulates a business intelligence research report in GitHub-flavored Markdown.
   - Structures output into Executive Summary, Empirical Evidence, Operational Interventions, and Model Integrity notes.
   - Records audit traces with nanosecond execution timings into SQLite.

---

## 3. Security & Secret Management

- **Zero Client-Side Exposure**: `GEMINI_API_KEY` is strictly prohibited from entering client bundles or frontend requests.
- **Environment-Driven Configuration**: Settings are validated at boot via Pydantic Settings (`backend/app/config.py`).
- **Graceful Diagnostic State**: If `GEMINI_API_KEY` is not provided, AURORA does NOT fabricate fake AI responses. It operates in deterministic statistical mode and returns diagnostic health indicators prompting the administrator to supply credentials.

---

## 4. Database Schema (SQLite Async)

- **`analysis_sessions`**: Primary log of research runs, user queries, status, duration, and final markdown report.
- **`agent_execution_traces`**: Fine-grained audit log recording agent role, thoughts, actions, and observations per step.
- **`dataset_registry`**: Metadata index of available dataset files in `backend/data/olist`.
