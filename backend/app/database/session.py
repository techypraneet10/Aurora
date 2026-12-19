from typing import Any, AsyncGenerator, Dict
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy import text
from app.config import get_settings
from app.database.base import Base
from app.utils.logger import logger

settings = get_settings()


def _build_async_engine():
    dialect = settings.active_dialect
    echo = settings.DEBUG and settings.ENVIRONMENT == "development"

    if dialect == "postgresql":
        async_dsn = settings.postgres_app_dsn.replace("postgresql+psycopg://", "postgresql+asyncpg://")
        return create_async_engine(
            async_dsn,
            echo=echo,
            future=True,
            pool_size=settings.POSTGRES_POOL_SIZE,
            max_overflow=settings.POSTGRES_MAX_OVERFLOW,
            pool_pre_ping=True,
            connect_args={
                "timeout": settings.POSTGRES_CONNECT_TIMEOUT_S,
                "server_settings": {
                    "statement_timeout": str(settings.POSTGRES_STATEMENT_TIMEOUT_MS),
                },
            },
        )

    return create_async_engine(
        settings.DATABASE_URL,
        echo=echo,
        future=True,
    )


engine = _build_async_engine()

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


def get_active_dialect() -> str:
    return get_settings().active_dialect


async def set_rls_workspace_context(db: AsyncSession, workspace_id: str) -> None:
    """Bind transaction-local PostgreSQL RLS workspace context (never leaks across pool)."""
    if get_active_dialect() == "postgresql" and workspace_id:
        await db.execute(
            text("SELECT set_config('app.current_workspace_id', :ws_id, true)"),
            {"ws_id": workspace_id},
        )


async def init_db() -> None:
    """
    Initialize application metadata tables when running on SQLite.
    On PostgreSQL, schema is managed via Alembic migrations.
    """
    try:
        if settings.active_dialect == "postgresql":
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
                env = (settings.ENVIRONMENT or "development").strip().lower()
                if env in ("production", "staging"):
                    row = (
                        await conn.execute(
                            text(
                                "SELECT current_user, rolsuper, rolbypassrls "
                                "FROM pg_roles WHERE rolname = current_user"
                            )
                        )
                    ).first()
                    if row and (row[1] or row[2]):
                        raise RuntimeError(
                            f"Unsafe runtime PostgreSQL role '{row[0]}' (rolsuper={row[1]}, rolbypassrls={row[2]}) "
                            "is forbidden in production/staging."
                        )
            logger.info("PostgreSQL connectivity verified (schema managed by Alembic).")
            return

        async with engine.begin() as conn:
            import app.models.audit  # noqa: F401
            import app.models.auth  # noqa: F401
            import app.models.llmops  # noqa: F401
            await conn.run_sync(Base.metadata.create_all)
        logger.info(f"Database initialized successfully: {settings.DATABASE_URL}")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}", exc_info=True)
        raise


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency that provides an asynchronous database session.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def check_database_health() -> Dict[str, Any]:
    """
    Checks connectivity and returns active dialect metadata without exposing credentials.
    """
    dialect = get_active_dialect()
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return {"connected": True, "dialect": dialect, "error": None}
    except Exception as e:
        return {"connected": False, "dialect": dialect, "error": str(e)}
