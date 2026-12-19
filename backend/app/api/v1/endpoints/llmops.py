import json
from typing import Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db
from app.evaluation.normalizer import compute_percentile
from app.llmops.observability import observability_service
from app.llmops.pricing import MODEL_PRICING_REGISTRY
from app.models.llmops import BenchmarkCaseResultRecord, BenchmarkRunRecord, InvestigationTraceRecord
from app.security.auth_service import require_permission
from app.security.rbac import Permission, ServerAccessContext

router = APIRouter()


@router.get("/overview", summary="Workspace LLMOps & Telemetry Overview")
async def get_llmops_overview(
    ctx: ServerAccessContext = Depends(require_permission(Permission.INVESTIGATION_READ)),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    res = await db.execute(
        select(InvestigationTraceRecord).where(InvestigationTraceRecord.workspace_id == ctx.workspace_id)
    )
    traces = res.scalars().all()
    latencies = [t.total_duration_ms for t in traces if t.total_duration_ms is not None]
    measured_toks = [t.total_tokens for t in traces if t.tokens_available and t.total_tokens is not None]
    costs = [t.estimated_cost_usd for t in traces if t.estimated_cost_usd is not None]

    return {
        "workspace_id": ctx.workspace_id,
        "telemetry_mode": observability_service.get_mode(),
        "total_attempted": len(traces),
        "completed": sum(1 for t in traces if t.final_status == "completed"),
        "failed": sum(1 for t in traces if t.final_status == "failed"),
        "partial": sum(1 for t in traces if t.final_status == "partial"),
        "cancelled": sum(1 for t in traces if t.final_status == "cancelled"),
        "avg_latency_ms": round(sum(latencies) / len(latencies), 2) if latencies else 0.0,
        "p50_latency_ms": compute_percentile(latencies, 50),
        "p95_latency_ms": compute_percentile(latencies, 95),
        "total_measured_tokens": sum(measured_toks) if measured_toks else None,
        "estimated_cost_usd": round(sum(costs), 6) if costs else None,
        "total_retries": sum(t.retry_count for t in traces),
        "fallback_count": sum(1 for t in traces if t.fallback_used),
    }


@router.get("/traces", summary="Workspace Investigation Trace Explorer")
async def list_workspace_traces(
    limit: int = 30,
    ctx: ServerAccessContext = Depends(require_permission(Permission.INVESTIGATION_READ)),
    db: AsyncSession = Depends(get_db),
) -> List[Dict[str, Any]]:
    res = await db.execute(
        select(InvestigationTraceRecord)
        .where(InvestigationTraceRecord.workspace_id == ctx.workspace_id)
        .order_by(InvestigationTraceRecord.created_at.desc())
        .limit(min(max(limit, 1), 100))
    )
    traces = res.scalars().all()
    return [
        {
            "trace_id": t.trace_id,
            "run_id": t.run_id,
            "final_status": t.final_status,
            "model_id": t.model_id,
            "prompt_version": t.prompt_version,
            "execution_mode": t.execution_mode,
            "total_duration_ms": t.total_duration_ms,
            "input_tokens": t.input_tokens,
            "output_tokens": t.output_tokens,
            "total_tokens": t.total_tokens,
            "tokens_available": t.tokens_available,
            "model_calls": t.model_calls,
            "retry_count": t.retry_count,
            "fallback_used": t.fallback_used,
            "estimated_cost_usd": t.estimated_cost_usd,
            "langfuse_exported": t.langfuse_exported,
            "telemetry_mode": t.telemetry_mode,
            "spans": json.loads(t.spans_json) if t.spans_json else {},
            "created_at": t.created_at.isoformat() if t.created_at else None,
        }
        for t in traces
    ]


@router.get("/benchmarks", summary="List Benchmark Evaluation Runs")
async def list_benchmark_runs(
    ctx: ServerAccessContext = Depends(require_permission(Permission.DATASET_LIST)),
    db: AsyncSession = Depends(get_db),
) -> List[Dict[str, Any]]:
    res = await db.execute(select(BenchmarkRunRecord).order_by(BenchmarkRunRecord.created_at.desc()).limit(20))
    runs = res.scalars().all()
    return [
        {
            "benchmark_run_id": r.benchmark_run_id,
            "benchmark_name": r.benchmark_name,
            "split": r.split,
            "dataset_checksum": r.dataset_checksum,
            "model_id": r.model_id,
            "prompt_version": r.prompt_version,
            "total_cases": r.total_cases,
            "completed_cases": r.completed_cases,
            "failed_cases": r.failed_cases,
            "execution_accuracy": r.execution_accuracy,
            "sql_validity_rate": r.sql_validity_rate,
            "sql_execution_rate": r.sql_execution_rate,
            "first_pass_accuracy": r.first_pass_accuracy,
            "investigation_success_rate": r.investigation_success_rate,
            "evidence_coverage": r.evidence_coverage,
            "evidence_correctness": r.evidence_correctness,
            "p50_latency_ms": r.p50_latency_ms,
            "p95_latency_ms": r.p95_latency_ms,
            "total_tokens": r.total_tokens,
            "estimated_cost_usd": r.estimated_cost_usd,
            "summary": json.loads(r.summary_json) if r.summary_json else {},
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in runs
    ]


@router.get("/benchmarks/{benchmark_run_id}/cases", summary="List Benchmark Case Results")
async def list_benchmark_cases(
    benchmark_run_id: str,
    ctx: ServerAccessContext = Depends(require_permission(Permission.DATASET_LIST)),
    db: AsyncSession = Depends(get_db),
) -> List[Dict[str, Any]]:
    res = await db.execute(
        select(BenchmarkCaseResultRecord)
        .where(BenchmarkCaseResultRecord.benchmark_run_id == benchmark_run_id)
        .order_by(BenchmarkCaseResultRecord.case_id.asc())
    )
    rows = res.scalars().all()
    if not rows:
        raise HTTPException(status_code=404, detail="Benchmark run not found.")
    return [
        {
            "case_id": r.case_id,
            "split": r.split,
            "category": r.category,
            "passed": r.passed,
            "failure_category": r.failure_category,
            "execution_time_ms": r.execution_time_ms,
            "sql_valid": r.sql_valid,
            "sql_executed": r.sql_executed,
            "first_pass": r.first_pass,
            "fallback_used": r.fallback_used,
            "retry_count": r.retry_count,
            "input_tokens": r.input_tokens,
            "output_tokens": r.output_tokens,
            "evidence_ok": r.evidence_ok,
        }
        for r in rows
    ]


@router.get("/pricing", summary="Versioned LLM Pricing Registry")
async def get_pricing_registry(
    ctx: ServerAccessContext = Depends(require_permission(Permission.METRIC_READ)),
) -> Dict[str, Any]:
    return {k: v.model_dump() for k, v in MODEL_PRICING_REGISTRY.items()}
