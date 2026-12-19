"""
Official Python MCP Server for AURORA V2.
Exposes the four governed analytics tools over stdio (or Streamable HTTP when mounted):
  - list_datasets
  - describe_schema
  - validate_plan
  - execute_query

Authentication for stdio transport uses AURORA_MCP_TOKEN from the environment
(never trusted from client-supplied identity arguments).
"""
import asyncio
import os
from typing import Any, Dict, List, Optional
from mcp.server import MCPServer

from app.database.session import AsyncSessionLocal
from app.mcp.service import mcp_governance_service

mcp_server = MCPServer(
    name="aurora-v2-analytics",
    title="AURORA V2 Governed Analytics MCP Server",
    version="3.0.0",
    instructions="Authenticated, workspace-isolated analytics tools backed by Semantic Catalog v2.0.0.",
)


async def _get_stdio_token() -> str:
    tok = os.getenv("AURORA_MCP_TOKEN", "").strip()
    if not tok:
        raise PermissionError("AURORA_MCP_TOKEN environment variable is required for MCP access.")
    return tok


@mcp_server.tool()
async def list_datasets(search: Optional[str] = None, limit: int = 20) -> Dict[str, Any]:
    """List datasets the authenticated principal is permitted to discover."""
    token = await _get_stdio_token()
    async with AsyncSessionLocal() as db:
        ctx = await mcp_governance_service.authenticate_token(db, token)
        return await mcp_governance_service.list_datasets(db, ctx, search=search, limit=limit)


@mcp_server.tool()
async def describe_schema(
    dataset_id: str,
    metric_ids: Optional[List[str]] = None,
    tables: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Return authorized schema, business metrics, and approved relationships for a dataset."""
    token = await _get_stdio_token()
    async with AsyncSessionLocal() as db:
        ctx = await mcp_governance_service.authenticate_token(db, token)
        return await mcp_governance_service.describe_schema(db, ctx, dataset_id=dataset_id, metric_ids=metric_ids, tables=tables)


@mcp_server.tool()
async def validate_plan(dataset_id: str, plan: Dict[str, Any]) -> Dict[str, Any]:
    """Validate a typed investigation plan and bind a short-lived validation_id to the principal & workspace."""
    token = await _get_stdio_token()
    async with AsyncSessionLocal() as db:
        ctx = await mcp_governance_service.authenticate_token(db, token)
        return await mcp_governance_service.validate_plan(db, ctx, dataset_id=dataset_id, plan=plan)


@mcp_server.tool()
async def execute_query(
    validation_id: str,
    step_id: str,
    parameters: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Execute an approved step from a previously validated plan using the restricted analytics role."""
    token = await _get_stdio_token()
    async with AsyncSessionLocal() as db:
        ctx = await mcp_governance_service.authenticate_token(db, token)
        return await mcp_governance_service.execute_query(db, ctx, validation_id=validation_id, step_id=step_id, parameters=parameters)


if __name__ == "__main__":
    asyncio.run(mcp_server.run_stdio_async())
