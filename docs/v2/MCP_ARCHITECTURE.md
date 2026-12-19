# AURORA V2 — MCP Architecture

## 1. Overview
AURORA V2 integrates the **official Python MCP SDK (`mcp==2.3.0`)** via `MCPServer("aurora-v2-analytics")` (`backend/app/mcp/server.py`) backed by the shared governance layer `MCPGovernanceService` (`backend/app/mcp/service.py`).

```mermaid
flowchart LR
    CLIENT["Authorized MCP Client\n(stdio / Streamable HTTP)"] -->|"AURORA_MCP_TOKEN\n(Never trust tool-arg identity)"| SERVER["MCPServer\naurora-v2-analytics"]
    SERVER --> GOV["MCPGovernanceService\n(AuthN + RBAC + Rate Limit + Audit)"]
    GOV --> CAT["SemanticCatalogService v2.0.0\n(Workspace-Filtered)"]
    GOV --> VAL["SQLValidator + DAG Validator\n(Plan Hash + TTL Binding)"]
    GOV --> EXEC["sql_executor\n(aurora_analytics READ ONLY)"]
    EXEC --> PG[("PostgreSQL 16.8")]
```

---

## 2. Security Guarantees
1. **Shared Governance:** MCP tools enforce the exact same `resolve_token_to_context`, `Permission` matrix, `DatasetPermission`, `SQLValidator`, and `SecurityAuditEvent` pipeline as FastAPI.
2. **No Unrestricted SQL Tool:** There is no raw `run_sql` tool; `execute_query` only executes a step from a previously validated, hash-bound, non-expired `ValidatedPlanRecord` owned by the same `(user_id, workspace_id)`.
3. **Zero Internal Self-Calls:** LangGraph V2 continues calling internal Python services directly rather than making network round-trips back into its own MCP server.
