import io
import time
from typing import Any, Dict
from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import StreamingResponse
from app.graph.workflow import aurora_workflow
from app.schemas.analysis import (
    ChartConfig,
    ExportReportRequest,
    InsightRequest,
    InsightResponse,
)
from app.security.auth_service import require_permission
from app.security.rbac import Permission, ServerAccessContext
from app.services.chart_service import chart_service
from app.services.report_export_service import report_export_service
from app.utils.logger import logger

router = APIRouter()


@router.post(
    "/insights",
    response_model=InsightResponse,
    status_code=status.HTTP_200_OK,
    summary="Execute Query, Perform Analytics, and Generate AI Insights with Visualizations via LangGraph",
    description="""
    Translates a natural language question into verified SQLite SQL, executes it against the
    Olist database, performs Pandas statistical analysis (metrics, rankings, trends, anomalies),
    infers optimal chart visualization configurations (Recharts), and synthesizes executive AI
    insights, direct answers, and business implications via the LangGraph multi-agent workflow.
    """,
)
async def generate_insights(
    request: InsightRequest,
    ctx: ServerAccessContext = Depends(require_permission(Permission.INVESTIGATION_CREATE)),
) -> InsightResponse:
    """
    Executes the multi-agent LangGraph workflow:
    START -> Planner -> SQL Agent -> Analyst -> Insight Generator -> Visualization -> Reporter -> END
    """
    start_total = time.perf_counter()
    logger.info(f"Received request for AI insights via LangGraph workflow: '{request.question}'")

    try:
        initial_state = {
            "user_question": request.question,
            "query": request.question,
            "max_rows": request.max_rows or 500,
            "traces": [],
            "errors": [],
        }

        final_state = await aurora_workflow.ainvoke(initial_state)
        final_resp = final_state.get("final_response", {})

        # Override total_time_ms with exact wall-clock perf_counter
        total_ms = round((time.perf_counter() - start_total) * 1000, 2)
        final_resp["total_time_ms"] = total_ms

        return InsightResponse(**final_resp)

    except Exception as e:
        logger.error(f"Failed to generate analysis insights: {e}", exc_info=True)
        total_ms = round((time.perf_counter() - start_total) * 1000, 2)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Insight generation workflow failed: {str(e)}",
        )


@router.post(
    "/visualization",
    response_model=ChartConfig,
    summary="Generate Structured Chart Configuration for Query Results",
    description="Determines optimal chart type (bar, line, area, pie, kpi) and formats data for Recharts.",
)
async def get_visualization(
    request: Dict[str, Any],
    ctx: ServerAccessContext = Depends(require_permission(Permission.METRIC_READ)),
) -> ChartConfig:
    """Infers and formats chart visualization parameters from raw records."""
    records = request.get("records", [])
    columns = request.get("columns", [])
    question = request.get("question", "Query Visualization")
    analysis = request.get("analysis")

    cfg = chart_service.generate_chart_config(
        records=records,
        columns=columns,
        question=question,
        analysis=analysis,
    )
    return ChartConfig(**cfg)


@router.post(
    "/export/csv",
    summary="Download Query Results as CSV",
    description="Streams a formatted CSV download containing the query results.",
)
async def export_csv(
    request: ExportReportRequest,
    ctx: ServerAccessContext = Depends(require_permission(Permission.REPORT_EXPORT)),
):
    """Generates and downloads a CSV file containing query results."""
    try:
        csv_bytes = report_export_service.generate_csv(
            records=request.records,
            columns=request.columns,
        )
        return StreamingResponse(
            io.BytesIO(csv_bytes),
            media_type="text/csv",
            headers={
                "Content-Disposition": 'attachment; filename="aurora_query_results.csv"',
                "Content-Type": "text/csv; charset=utf-8",
            },
        )
    except Exception as e:
        logger.error(f"Failed to generate CSV export: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"CSV generation failed: {str(e)}")


@router.post(
    "/export/pdf",
    summary="Download Publication-Ready Executive PDF Report",
    description="Generates a styled, publication-ready PDF executive report containing answers, insights, SQL, and data.",
)
async def export_pdf(
    request: ExportReportRequest,
    ctx: ServerAccessContext = Depends(require_permission(Permission.REPORT_EXPORT)),
):
    """Generates and downloads a formatted PDF executive report."""
    try:
        pdf_bytes = report_export_service.generate_pdf_report(request.model_dump())
        return StreamingResponse(
            io.BytesIO(pdf_bytes),
            media_type="application/pdf",
            headers={
                "Content-Disposition": 'attachment; filename="aurora_business_report.pdf"',
                "Content-Type": "application/pdf",
            },
        )
    except Exception as e:
        logger.error(f"Failed to generate PDF report: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"PDF generation failed: {str(e)}")
