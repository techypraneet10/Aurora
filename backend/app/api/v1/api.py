from fastapi import APIRouter
from app.api.v1.endpoints import agents, analysis, analytics, auth, auth_gateway, dataset, governance, health, investigations, llmops, sql

api_router = APIRouter()

# Mount feature routers
api_router.include_router(health.router, tags=["Health & Diagnostics"])
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication & Workspace Sessions"])
api_router.include_router(auth_gateway.router, prefix="/auth", tags=["Authentication Gateway"])
api_router.include_router(governance.router, prefix="/governance", tags=["RBAC & Security Governance"])
api_router.include_router(llmops.router, prefix="/llmops", tags=["LLMOps Observability & AI Benchmarks"])
api_router.include_router(dataset.router, prefix="/dataset", tags=["Olist Dataset & Schema Management"])
api_router.include_router(analytics.router, prefix="/analytics", tags=["Business Intelligence & Analytics"])
api_router.include_router(analysis.router, prefix="/analysis", tags=["AI Business Insights & Analysis"])
api_router.include_router(agents.router, prefix="/agents", tags=["Autonomous Research Agents"])
api_router.include_router(investigations.router, prefix="/investigations", tags=["V2 Multi-Step Investigations"])
api_router.include_router(sql.router, prefix="/sql", tags=["Natural Language SQL Agent"])

