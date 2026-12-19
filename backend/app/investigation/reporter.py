from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from app.investigation.models import (
    ContributionAnalysis,
    EvidenceRecord,
    ExplainableInsights,
    IntentClassification,
    InvestigationPlan,
    RunStatus,
    SchemaDiscoveryResult,
    StageTelemetry,
    StepExecutionResult,
)
from app.services.chart_service import chart_service


def build_investigation_charts(
    question: str,
    step_results: Dict[str, StepExecutionResult],
    contribution: Optional[ContributionAnalysis],
) -> List[Dict[str, Any]]:
    charts: List[Dict[str, Any]] = []
    if contribution:
        # 1. Period Totals Comparison Bar Chart
        charts.append(
            {
                "chart_type": "bar",
                "title": f"Merchandise Revenue Comparison ({contribution.previous_period} vs {contribution.current_period})",
                "x_axis": "quarter_label",
                "y_axis": "merchandise_revenue",
                "labels": [contribution.previous_period, contribution.current_period],
                "series": [{"key": "merchandise_revenue", "name": "Merchandise Revenue (BRL)", "color": "#2563EB"}],
                "data": [
                    {"quarter_label": contribution.previous_period, "merchandise_revenue": contribution.previous_total},
                    {"quarter_label": contribution.current_period, "merchandise_revenue": contribution.current_total},
                ],
                "available_chart_types": ["bar", "line"],
                "unit": "BRL",
            }
        )
        # 2. Top Contributors Chart
        charts.append(
            {
                "chart_type": "bar",
                "title": f"Top 5 {contribution.dimension} Contributors to Revenue Change",
                "x_axis": "group",
                "y_axis": "absolute_change",
                "labels": [c.group for c in contribution.top_contributors],
                "series": [
                    {"key": "previous_value", "name": f"{contribution.previous_period} (BRL)", "color": "#94A3B8"},
                    {"key": "current_value", "name": f"{contribution.current_period} (BRL)", "color": "#2563EB"},
                    {"key": "absolute_change", "name": "Net Change (BRL)", "color": "#F59E0B"},
                ],
                "data": [
                    {
                        "group": c.group,
                        "previous_value": c.previous_value,
                        "current_value": c.current_value,
                        "absolute_change": c.absolute_change,
                    }
                    for c in contribution.top_contributors
                ],
                "available_chart_types": ["bar"],
                "unit": "BRL",
            }
        )
        return charts

    first_res = next(iter(step_results.values()), None)
    if first_res and first_res.records:
        cfg = chart_service.generate_chart_config(
            question=question,
            records=first_res.records,
            columns=first_res.columns,
            analysis={},
        )
        charts.append(cfg)
    return charts


def build_kpi_cards(
    step_results: Dict[str, StepExecutionResult],
    contribution: Optional[ContributionAnalysis],
) -> List[Dict[str, Any]]:
    if contribution:
        pct_str = f"{contribution.overall_pct_change:+.2f}%" if contribution.overall_pct_change is not None else "N/A"
        return [
            {
                "label": f"{contribution.previous_period} Merchandise Revenue",
                "value": f"R$ {contribution.previous_total:,.2f}",
                "metric_id": "merchandise_revenue",
            },
            {
                "label": f"{contribution.current_period} Merchandise Revenue",
                "value": f"R$ {contribution.current_total:,.2f}",
                "metric_id": "merchandise_revenue",
            },
            {
                "label": "Quarter-over-Quarter Net Change",
                "value": f"R$ {contribution.overall_change:+,.2f} ({pct_str})",
                "metric_id": "merchandise_revenue",
            },
            {
                "label": "Contribution Reconciliation",
                "value": "Reconciled" if contribution.reconciled else f"Delta R$ {contribution.reconciliation_delta:.2f}",
                "metric_id": "merchandise_revenue",
            },
        ]
    return []


def assemble_final_report(
    run_id: str,
    question: str,
    status: RunStatus,
    intent: IntentClassification,
    schema_info: Optional[SchemaDiscoveryResult],
    plan: Optional[InvestigationPlan],
    step_results: Dict[str, StepExecutionResult],
    stats: Dict[str, Any],
    contribution: Optional[ContributionAnalysis],
    evidence_records: List[EvidenceRecord],
    insights: Optional[ExplainableInsights],
    stage_telemetry: List[StageTelemetry],
    errors: List[str],
    warnings: List[str],
    total_duration_ms: float,
    retry_count: int,
    gemini_calls: int,
) -> Dict[str, Any]:
    charts = build_investigation_charts(question, step_results, contribution) if insights else []
    kpis = build_kpi_cards(step_results, contribution)

    all_steps_count = len(plan.steps) if plan else 0
    succeeded_steps = sum(1 for r in step_results.values() if r.status in ("success", "empty"))
    completeness = "complete"
    if status == RunStatus.NEEDS_CLARIFICATION:
        completeness = "needs_clarification"
    elif status == RunStatus.CANCELLED:
        completeness = "cancelled"
    elif status == RunStatus.DENIED:
        completeness = "denied"
    elif status == RunStatus.PARTIAL:
        completeness = "partial"
    elif status == RunStatus.FAILED:
        completeness = "failed"
    elif any(r.truncated for r in step_results.values()):
        completeness = "truncated"

    # Primary flat records for backward-compatible CSV/PDF export
    primary_records: List[Dict[str, Any]] = []
    primary_columns: List[str] = []
    primary_sql = ""
    if contribution:
        primary_columns = [
            "group",
            "previous_value",
            "current_value",
            "absolute_change",
            "pct_change",
            "contribution_to_net_change_pct",
            "status",
        ]
        primary_records = [c.model_dump() for c in contribution.all_groups]
        if "step_3" in step_results:
            primary_sql = step_results["step_3"].sql
    elif step_results:
        first_res = next(iter(step_results.values()))
        primary_records = first_res.records
        primary_columns = first_res.columns
        primary_sql = first_res.sql

    return {
        "run_id": run_id,
        "status": status.value,
        "execution_completeness": completeness,
        "original_question": question,
        "direct_answer": (
            insights.direct_answer
            if insights
            else (intent.clarification_reason or intent.unsupported_reason or "; ".join(errors) or f"Investigation ended with status '{status.value}'.")
        ),
        "executive_summary": insights.executive_summary if insights else "",
        "intent": intent.model_dump(),
        "clarification_questions": [c.model_dump() for c in intent.clarification_questions],
        "resolved_metrics": schema_info.approved_metrics if schema_info else [],
        "investigation_scope": {
            "dataset_id": schema_info.dataset_id if schema_info else "olist_brazilian_ecommerce",
            "dataset_version": schema_info.dataset_version if schema_info else "1.0.0",
            "catalog_version": schema_info.catalog_version if schema_info else "2.0.0",
            "dialect": schema_info.dialect if schema_info else "postgresql",
            "historical_date_coverage": schema_info.historical_date_coverage if schema_info else "2016-09-04 to 2018-10-17",
        },
        "comparison_periods": (
            [contribution.previous_period, contribution.current_period]
            if contribution
            else (plan.time_windows if plan else [])
        ),
        "plan": plan.model_dump() if plan else None,
        "step_results": {k: v.model_dump() for k, v in step_results.items()},
        "kpi_cards": kpis,
        "statistical_results": stats,
        "contribution_analysis": contribution.model_dump() if contribution else None,
        "chart_configs": charts,
        "evidence_records": [e.model_dump() for e in evidence_records],
        "insights": insights.model_dump() if insights else None,
        "data_quality_warnings": (insights.data_limitations if insights else []) + warnings,
        "follow_up_questions": insights.follow_up_questions if insights else [],
        "stage_telemetry": [s.model_dump() for s in stage_telemetry],
        "errors": errors,
        "export_metadata": {
            "run_id": run_id,
            "dataset_version": schema_info.dataset_version if schema_info else "1.0.0",
            "catalog_version": schema_info.catalog_version if schema_info else "2.0.0",
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "steps_succeeded": succeeded_steps,
            "steps_total": all_steps_count,
            "retry_count": retry_count,
            "gemini_calls": gemini_calls,
            "total_duration_ms": total_duration_ms,
        },
        # Backward-compatible export fields
        "generated_sql": primary_sql,
        "records": primary_records,
        "columns": primary_columns,
    }
