from contextlib import asynccontextmanager
from typing import AsyncGenerator
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.api.v1.api import api_router
from app.config import get_settings
from app.database.session import init_db
from app.services.dataset_service import dataset_service
from app.utils.logger import logger

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Application lifespan manager:
    Initializes SQLite tables and verifies dataset availability on startup.
    """
    logger.info("==================================================")
    logger.info(f" Starting {settings.PROJECT_NAME} v{settings.VERSION}")
    logger.info(f" Environment: {settings.ENVIRONMENT}")
    logger.info(f" Gemini Model: {settings.GEMINI_MODEL}")
    logger.info(f" Gemini Configured: {settings.is_gemini_configured}")
    logger.info("==================================================")

    # 1. Initialize SQLite Database Tables
    try:
        await init_db()
    except Exception as e:
        logger.error(f"Critical error initializing database: {e}")

    # 2. Check Olist Sample Dataset
    try:
        sample_file = dataset_service.get_dataset_path("sample_orders.csv")
        if sample_file.exists():
            df = dataset_service.load_dataset("sample_orders.csv")
            logger.info(f"Loaded Olist dataset cache: {len(df)} orders ready for analytics.")
        else:
            logger.warning(f"Olist sample dataset not found at {sample_file}.")
    except Exception as e:
        logger.warning(f"Could not pre-load sample dataset: {e}")

    yield

    logger.info(f"Shutting down {settings.PROJECT_NAME}...")


def create_application() -> FastAPI:
    """
    Factory function to configure and instantiate the FastAPI application.
    """
    app = FastAPI(
        title=settings.PROJECT_NAME,
        version=settings.VERSION,
        description=settings.DESCRIPTION,
        openapi_url=f"{settings.API_V1_STR}/openapi.json",
        docs_url=f"{settings.API_V1_STR}/docs",
        redoc_url=f"{settings.API_V1_STR}/redoc",
        lifespan=lifespan,
    )

    # Configure Cross-Origin Resource Sharing (CORS)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_origin_regex=r"^https?://.*\.trycloudflare\.com$",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Mount API Router
    app.include_router(api_router, prefix=settings.API_V1_STR)

    @app.get("/", summary="Root Status")
    async def root() -> dict:
        return {
            "name": settings.PROJECT_NAME,
            "version": settings.VERSION,
            "description": settings.DESCRIPTION,
            "docs": f"{settings.API_V1_STR}/docs",
            "health": f"{settings.API_V1_STR}/health",
            "gemini_ready": settings.is_gemini_configured,
        }

    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        logger.error(f"Unhandled exception on {request.url.path}: {exc}", exc_info=True)
        return JSONResponse(
            status_code=500,
            content={"detail": "An internal server error occurred.", "path": request.url.path},
        )

    return app


app = create_application()
