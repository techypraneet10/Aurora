from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from app.security.auth_service import require_permission
from app.security.rbac import Permission, ServerAccessContext
from app.schemas.dataset import (
    DatasetStatusResponse,
    FullSchemaResponse,
    IngestionSummaryResponse,
    TableInfo,
    TablePreviewResponse,
)
from app.semantic.catalog_service import semantic_catalog_service
from app.semantic.models import SemanticCatalog
from app.services.olist_ingestion import olist_ingestion_service
from app.services.schema_service import schema_discovery_service
from app.utils.logger import logger

router = APIRouter()


@router.get("/status", response_model=DatasetStatusResponse, summary="Olist Ingestion Status")
async def get_dataset_status(
    ctx: ServerAccessContext = Depends(require_permission(Permission.DATASET_LIST)),
) -> DatasetStatusResponse:
    """
    Returns the real-time database status for authorized Olist tables.
    """
    if not ctx.has_dataset_access("olist_brazilian_ecommerce"):
        raise HTTPException(status_code=403, detail="Dataset access denied.")
    try:
        allowed_names = {t.table_name for t in semantic_catalog_service.get_authorized_tables(ctx)}
        summary = olist_ingestion_service.get_ingestion_summary()
        tables_list = [
            TableInfo(
                table_name=t["table_name"],
                row_count=t["row_count"],
                column_count=t["column_count"],
                columns=t["columns"],
            )
            for t in summary.get("tables", [])
            if t["table_name"] in allowed_names
        ]
        return DatasetStatusResponse(
            status=summary["status"],
            total_tables=len(tables_list),
            expected_tables=summary["expected_tables"],
            total_records=summary["total_records"],
            database_size_mb=summary["database_size_mb"],
            tables=tables_list,
        )
    except Exception as e:
        logger.error(f"Error fetching dataset status: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to fetch dataset status: {e}")


@router.get("/tables", response_model=List[TableInfo], summary="Discovered Database Tables")
async def list_tables(
    ctx: ServerAccessContext = Depends(require_permission(Permission.DATASET_LIST)),
) -> List[TableInfo]:
    """
    Returns all authorized tables with their row counts, column counts, and column lists.
    """
    if not ctx.has_dataset_access("olist_brazilian_ecommerce"):
        raise HTTPException(status_code=403, detail="Dataset access denied.")
    try:
        allowed_names = {t.table_name for t in semantic_catalog_service.get_authorized_tables(ctx)}
        summary = olist_ingestion_service.get_ingestion_summary()
        return [
            TableInfo(
                table_name=t["table_name"],
                row_count=t["row_count"],
                column_count=t["column_count"],
                columns=t["columns"],
            )
            for t in summary.get("tables", [])
            if t["table_name"] in allowed_names
        ]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list tables: {e}")


@router.get("/schema", response_model=FullSchemaResponse, summary="Schema Architecture & Entity Relationships")
async def get_schema_details(
    ctx: ServerAccessContext = Depends(require_permission(Permission.DATASET_DESCRIBE)),
) -> FullSchemaResponse:
    """
    Discovers authorized schema details, columns, data types, primary keys,
    foreign key links, entity relationships, and revenue calculation semantics.
    """
    if not ctx.has_dataset_access("olist_brazilian_ecommerce"):
        raise HTTPException(status_code=403, detail="Dataset schema access denied.")
    try:
        schema = schema_discovery_service.discover_schema()
        return FullSchemaResponse(**schema)
    except Exception as e:
        logger.error(f"Error generating schema: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to discover schema: {e}")


@router.get("/preview/{table_name}", response_model=TablePreviewResponse, summary="Interactive Table Browser")
async def preview_table(
    table_name: str,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    search: Optional[str] = Query(default=None),
    ctx: ServerAccessContext = Depends(require_permission(Permission.DATASET_DESCRIBE)),
) -> TablePreviewResponse:
    """
    Previews records from an authorized Olist table with pagination and column typing.
    """
    allowed_names = {t.table_name for t in semantic_catalog_service.get_authorized_tables(ctx)}
    if table_name not in allowed_names:
        raise HTTPException(status_code=403, detail=f"Access denied for table '{table_name}'.")
    try:
        result = schema_discovery_service.preview_table(
            table_name=table_name, limit=limit, offset=offset, search=search
        )
        return TablePreviewResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error previewing table '{table_name}': {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to preview table: {e}")


@router.get("/summary", summary="Complete Olist Ingestion Audit Summary")
async def get_summary_report(
    ctx: ServerAccessContext = Depends(require_permission(Permission.DATASET_LIST)),
) -> Dict[str, Any]:
    """
    Returns complete dataset summary and ingestion audit stats.
    """
    if not ctx.has_dataset_access("olist_brazilian_ecommerce"):
        raise HTTPException(status_code=403, detail="Dataset access denied.")
    try:
        return olist_ingestion_service.get_ingestion_summary()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get summary: {e}")


@router.post("/ingest", response_model=IngestionSummaryResponse, summary="Trigger Olist CSV Ingestion")
async def trigger_ingestion(
    force: bool = Query(default=False),
    ctx: ServerAccessContext = Depends(require_permission(Permission.WORKSPACE_MANAGE)),
) -> IngestionSummaryResponse:
    """
    Executes or refreshes the full ingestion of all 9 Olist CSV files into SQLite.
    """
    try:
        report = olist_ingestion_service.ingest_all(force=force)
        return IngestionSummaryResponse(**report)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Ingestion failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {e}")


@router.get("/catalog", response_model=SemanticCatalog, summary="Enterprise Semantic Catalog")
async def get_semantic_catalog(
    ctx: ServerAccessContext = Depends(require_permission(Permission.DATASET_DESCRIBE)),
) -> SemanticCatalog:
    """
    Returns the authorized subset of the Enterprise Semantic Catalog for the current workspace.
    """
    cat = semantic_catalog_service.get_authorized_catalog(ctx)
    if not cat:
        raise HTTPException(status_code=403, detail="Semantic catalog access denied.")
    return cat


@router.get("/catalog/metrics", summary="Search Approved Business Metrics")
async def search_catalog_metrics(
    q: str = Query(default=""),
    ctx: ServerAccessContext = Depends(require_permission(Permission.METRIC_READ)),
) -> Dict[str, Any]:
    """
    Searches authorized business metric definitions in the Semantic Catalog.
    """
    allowed_ids = {m.metric_id for m in semantic_catalog_service.get_authorized_metrics(ctx)}
    metrics = [m for m in semantic_catalog_service.search_metrics(q) if m.metric_id in allowed_ids]
    return {
        "catalog_version": semantic_catalog_service.get_version(),
        "count": len(metrics),
        "metrics": [m.model_dump() for m in metrics],
    }


@router.get("/catalog/resolve", summary="Resolve Business Term or Metric")
async def resolve_catalog_term(
    term: str = Query(..., min_length=1),
    ctx: ServerAccessContext = Depends(require_permission(Permission.METRIC_READ)),
) -> Dict[str, Any]:
    """
    Resolves an ambiguous business term (e.g. 'revenue', 'gmv', 'freight') to its
    canonical metric definition if authorized.
    """
    res = semantic_catalog_service.resolve_metric(term)
    metric = res.get("metric")
    if metric:
        allowed_ids = {m.metric_id for m in semantic_catalog_service.get_authorized_metrics(ctx)}
        if metric.get("metric_id") not in allowed_ids:
            raise HTTPException(status_code=403, detail="Metric access denied.")
    return res


@router.get("/drift", summary="Schema Drift & Reconciliation Status")
async def get_schema_drift(
    ctx: ServerAccessContext = Depends(require_permission(Permission.DATASET_DESCRIBE)),
) -> Dict[str, Any]:
    """
    Compares live database tables and row counts against the Semantic Catalog.
    """
    if not ctx.has_dataset_access("olist_brazilian_ecommerce"):
        raise HTTPException(status_code=403, detail="Dataset access denied.")
    try:
        return schema_discovery_service.detect_schema_drift()
    except Exception as e:
        logger.error(f"Schema drift check failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Schema drift check failed: {e}")
