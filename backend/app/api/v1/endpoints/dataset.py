from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException, Query
from app.schemas.dataset import (
    DatasetStatusResponse,
    FullSchemaResponse,
    IngestionSummaryResponse,
    TableInfo,
    TablePreviewResponse,
)
from app.services.olist_ingestion import olist_ingestion_service
from app.services.schema_service import schema_discovery_service
from app.utils.logger import logger

router = APIRouter()


@router.get("/status", response_model=DatasetStatusResponse, summary="Olist SQLite Ingestion Status")
async def get_dataset_status() -> DatasetStatusResponse:
    """
    Returns the real-time SQLite database status for the 9 Olist tables:
    total records, tables loaded, and disk footprint.
    """
    try:
        summary = olist_ingestion_service.get_ingestion_summary()
        tables_list = [
            TableInfo(
                table_name=t["table_name"],
                row_count=t["row_count"],
                column_count=t["column_count"],
                columns=t["columns"],
            )
            for t in summary.get("tables", [])
        ]
        return DatasetStatusResponse(
            status=summary["status"],
            total_tables=summary["total_tables"],
            expected_tables=summary["expected_tables"],
            total_records=summary["total_records"],
            database_size_mb=summary["database_size_mb"],
            tables=tables_list,
        )
    except Exception as e:
        logger.error(f"Error fetching dataset status: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to fetch dataset status: {e}")


@router.get("/tables", response_model=List[TableInfo], summary="Discovered Database Tables")
async def list_tables() -> List[TableInfo]:
    """
    Returns all discovered tables with their row counts, column counts, and column lists.
    """
    try:
        summary = olist_ingestion_service.get_ingestion_summary()
        return [
            TableInfo(
                table_name=t["table_name"],
                row_count=t["row_count"],
                column_count=t["column_count"],
                columns=t["columns"],
            )
            for t in summary.get("tables", [])
        ]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list tables: {e}")


@router.get("/schema", response_model=FullSchemaResponse, summary="Schema Architecture & Entity Relationships")
async def get_schema_details() -> FullSchemaResponse:
    """
    Discovers complete schema details, columns, data types, primary keys,
    foreign key links, entity relationships, and revenue calculation semantics.
    """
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
) -> TablePreviewResponse:
    """
    Previews records from any of the 9 Olist tables with pagination and column typing.
    """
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
async def get_summary_report() -> Dict[str, Any]:
    """
    Returns complete dataset summary and ingestion audit stats.
    """
    try:
        return olist_ingestion_service.get_ingestion_summary()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get summary: {e}")


@router.post("/ingest", response_model=IngestionSummaryResponse, summary="Trigger Olist CSV Ingestion")
async def trigger_ingestion(force: bool = Query(default=False)) -> IngestionSummaryResponse:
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
