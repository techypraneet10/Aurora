from fastapi import APIRouter
from app.api.v1.endpoints import agents, analytics, dataset, health

api_router = APIRouter()

# Mount feature routers
api_router.include_router(health.router, tags=["Health & Diagnostics"])
api_router.include_router(dataset.router, prefix="/dataset", tags=["Olist Dataset & Schema Management"])
api_router.include_router(analytics.router, prefix="/analytics", tags=["Business Intelligence & Analytics"])
api_router.include_router(agents.router, prefix="/agents", tags=["Autonomous Research Agents"])
