import platform
import sys
from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from app.config import get_settings
from app.database.session import get_db
from app.schemas.health import (
    DatabaseStatus,
    DatasetStatus,
    GeminiConfigStatus,
    HealthResponse,
)
from app.services.dataset_service import dataset_service

router = APIRouter()
settings = get_settings()


@router.get("/health", response_model=HealthResponse, summary="AURORA System Health Diagnostic")
async def check_health(db: AsyncSession = Depends(get_db)) -> HealthResponse:
    """
    Comprehensive system health diagnostic endpoint checking:
    1. Async SQLite Database connectivity
    2. Backend Gemini API configuration status
    3. Olist dataset storage and accessibility
    4. System runtime environment diagnostics
    """
    # 1. Test Database
    db_connected = False
    db_error = None
    try:
        result = await db.execute(text("SELECT 1"))
        db_connected = result.scalar() == 1
    except Exception as e:
        db_error = str(e)

    # 2. Test Gemini API Key Configuration
    is_gemini_configured = settings.is_gemini_configured
    if is_gemini_configured:
        gemini_msg = f"Configured for model '{settings.GEMINI_MODEL}'. Real LLM agent reasoning active."
    else:
        gemini_msg = (
            "GEMINI_API_KEY is not configured in backend/.env. "
            "Deterministic empirical statistics and Scikit-Learn active; "
            "provide a key at https://aistudio.google.com/ to unlock live generative LLM synthesis."
        )

    # 3. Test Olist Dataset Availability
    from app.services.olist_ingestion import olist_ingestion_service
    ingest_summary = olist_ingestion_service.get_ingestion_summary()
    dataset_available = ingest_summary.get("total_tables", 0) > 0 or dataset_service.get_dataset_path("olist_orders_dataset.csv").exists()
    record_count = ingest_summary.get("total_records", 0)
    if record_count == 0:
        sample_path = dataset_service.get_dataset_path("sample_orders.csv")
        if sample_path.exists():
            try:
                record_count = len(dataset_service.load_dataset("sample_orders.csv"))
            except Exception:
                record_count = 0

    # Determine overall status
    is_healthy = db_connected and dataset_available
    overall_status = "healthy" if is_healthy else "degraded"

    return HealthResponse(
        status=overall_status,
        project=settings.PROJECT_NAME,
        version=settings.VERSION,
        timestamp=datetime.now(timezone.utc),
        environment=settings.ENVIRONMENT,
        database=DatabaseStatus(
            connected=db_connected,
            dialect=str(db.bind.dialect.name) if db.bind else "sqlite",
            error=db_error,
        ),
        gemini=GeminiConfigStatus(
            configured=is_gemini_configured,
            model=settings.GEMINI_MODEL,
            status_message=gemini_msg,
        ),
        dataset=DatasetStatus(
            available=dataset_available,
            data_dir="[redacted]",
            sample_orders_found=dataset_available,
            record_count=record_count,
        ),
        system={
            "python_version": sys.version.split(" ")[0],
            "os_platform": f"{platform.system()} {platform.release()}",
            "debug_mode": settings.DEBUG,
        },
    )


@router.get("/health/ping", summary="Quick Liveness Probe")
async def ping() -> dict:
    """Fast probe endpoint for container health checks and load balancers."""
    return {"status": "ok", "app": settings.PROJECT_NAME, "version": settings.VERSION}


@router.get("/health/ready", summary="Readiness Probe (DB & Migration Check)")
async def readiness(db: AsyncSession = Depends(get_db)) -> dict:
    """Verifies database connectivity and active Alembic migration version without exposing credentials."""
    try:
        await db.execute(text("SELECT 1"))
        dialect = str(db.bind.dialect.name) if db.bind else "sqlite"
        migration_rev = "sqlite_metadata"
        if dialect == "postgresql":
            res = await db.execute(text("SELECT version_num FROM alembic_version LIMIT 1"))
            migration_rev = res.scalar_one_or_none() or "uninitialized"
        return {
            "status": "ready",
            "dialect": dialect,
            "migration_revision": migration_rev,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    except Exception:
        return {"status": "not_ready", "timestamp": datetime.now(timezone.utc).isoformat()}
