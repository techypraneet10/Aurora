import asyncio
import json
import uuid
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database.session import AsyncSessionLocal, get_db
from app.investigation.models import RunStatus, validate_transition
from app.investigation.sql_and_execution import cancel_run_token
from app.investigation.workflow_v2 import run_investigation_v2
from app.llmops.observability import observability_service
from app.models.audit import InvestigationEvidenceRecord, InvestigationRun, InvestigationStepRecord
from app.models.llmops import InvestigationTraceRecord
from app.security.audit_service import record_security_event
from app.security.auth_service import build_server_access_context, require_permission
from app.security.rate_limiter import rate_limiter
from app.security.rbac import Permission, ServerAccessContext
from app.services.report_export_service import report_export_service
from app.utils.logger import logger

router = APIRouter()

# Track in-flight background tasks in memory (recovered on restart by recover_interrupted_investigations)
_ACTIVE_TASKS: Dict[str, asyncio.Task] = {}


class CreateInvestigationRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=2000)
    dataset_id: str = Field(default="olist_brazilian_ecommerce", max_length=128)
    clarification_answers: Dict[str, Any] = Field(default_factory=dict)
    max_rows: int = Field(default=500, ge=1, le=1000)
    background: bool = Field(default=False)
    dialect: Optional[str] = Field(default=None)


class ClarifyInvestigationRequest(BaseModel):
    clarification_answers: Dict[str, Any] = Field(default_factory=dict)


async def recover_interrupted_investigations() -> int:
    """
    Detect investigations left in 'running' or 'accepted' across a server restart
    and mark them 'failed' with execution_completeness='interrupted_by_restart'.
    Completed steps and evidence remain preserved.
    """
    from app.database.session import set_rls_workspace_context
    from app.models.auth import Workspace

    recovered = 0
    async with AsyncSessionLocal() as db:
        ws_rows = (await db.execute(select(Workspace.id))).scalars().all()
        ws_ids = list(dict.fromkeys([*ws_rows, "ws_legacy_admin"]))

    for ws_id in ws_ids:
        async with AsyncSessionLocal() as db:
            await set_rls_workspace_context(db, ws_id)
            res = await db.execute(
                select(InvestigationRun).where(
                    InvestigationRun.status.in_([RunStatus.RUNNING.value, RunStatus.ACCEPTED.value])
                )
            )
            stale_runs = res.scalars().all()
            ws_recovered = 0
            for run_rec in stale_runs:
                if run_rec.id not in _ACTIVE_TASKS:
                    run_rec.status = RunStatus.FAILED.value
                    run_rec.execution_completeness = "interrupted_by_restart"
                    ws_recovered += 1
                    recovered += 1
            if ws_recovered:
                await db.commit()
    if recovered:
        logger.warning(f"Restart recovery marked {recovered} interrupted investigation(s) as failed.")
    return recovered


async def _persist_report(
    db: AsyncSession,
    run_rec: InvestigationRun,
    report: Dict[str, Any],
) -> None:
    run_rec.status = report["status"]
    run_rec.execution_completeness = report.get("execution_completeness")
    run_rec.intent_json = json.dumps(report.get("intent"))
    run_rec.plan_json = json.dumps(report.get("plan"))
    run_rec.report_json = json.dumps(report)
    run_rec.total_duration_ms = report.get("export_metadata", {}).get("total_duration_ms", 0.0)
    scope = report.get("investigation_scope") or {}
    run_rec.dialect = scope.get("dialect", run_rec.dialect)
    run_rec.dataset_version = scope.get("dataset_version", run_rec.dataset_version)
    run_rec.catalog_version = scope.get("catalog_version", run_rec.catalog_version)

    for sid, step_data in (report.get("step_results") or {}).items():
        db.add(
            InvestigationStepRecord(
                run_id=run_rec.id,
                step_id=sid,
                result_id=step_data.get("result_id", ""),
                status=step_data.get("status", "unknown"),
                sql_text=step_data.get("sql", ""),
                sql_source=step_data.get("sql_source", "none"),
                row_count=step_data.get("row_count", 0),
                execution_time_ms=step_data.get("execution_time_ms", 0.0),
                result_json=json.dumps(step_data),
            )
        )

    for ev in report.get("evidence_records") or []:
        db.add(
            InvestigationEvidenceRecord(
                evidence_id=ev.get("evidence_id", ""),
                run_id=run_rec.id,
                step_id=ev.get("step_id", ""),
                result_id=ev.get("result_id", ""),
                metric_id=ev.get("metric_id", ""),
                metric_version=ev.get("metric_version", "2.0.0"),
                dataset_version=ev.get("dataset_version", "1.0.0"),
                catalog_version=ev.get("catalog_version", "2.0.0"),
                source_cell=ev.get("source_cell", ""),
                evidence_json=json.dumps(ev),
            )
        )

    # Persist privacy-safe root trace & optionally export to Langfuse (never breaks analytics)
    try:
        settings = get_settings()
        meta = report.get("export_metadata") or {}
        step_results = report.get("step_results") or {}
        fallback_used = any(s.get("sql_source") == "deterministic_fallback" for s in step_results.values())
        from app.services.gemini_client import gemini_service
        last_tel = gemini_service.last_call_telemetry or {}
        usage_events = [last_tel] if last_tel.get("tokens_available") else []

        trace_payload = observability_service.build_trace_payload(
            run_id=run_rec.id,
            investigation_id=run_rec.id,
            user_id=run_rec.owner_user_id,
            workspace_id=run_rec.workspace_id,
            dataset_version=run_rec.dataset_version,
            catalog_version=run_rec.catalog_version,
            model_id=settings.GEMINI_MODEL,
            prompt_version=settings.PROMPT_VERSION,
            execution_mode=(report.get("plan") or {}).get("planner_mode", "langgraph_v2"),
            final_status=report["status"],
            total_duration_ms=run_rec.total_duration_ms or 0.0,
            stage_telemetry=report.get("stage_telemetry") or [],
            step_results=step_results,
            usage_events=usage_events,
            retry_count=meta.get("retry_count", 0),
            model_calls=meta.get("gemini_calls", 0),
            fallback_used=fallback_used,
        )
        exported = observability_service.export_to_langfuse(trace_payload)
        db.add(
            InvestigationTraceRecord(
                trace_id=trace_payload["trace_id"],
                run_id=run_rec.id,
                investigation_id=run_rec.id,
                workspace_id=run_rec.workspace_id,
                pseudonymized_user_id=trace_payload["pseudonymized_user_id"],
                dataset_version=trace_payload["dataset_version"],
                catalog_version=trace_payload["catalog_version"],
                model_id=trace_payload["model_id"],
                prompt_version=trace_payload["prompt_version"],
                execution_mode=trace_payload["execution_mode"],
                final_status=trace_payload["final_status"],
                total_duration_ms=trace_payload["total_duration_ms"],
                input_tokens=trace_payload["input_tokens"],
                output_tokens=trace_payload["output_tokens"],
                cached_tokens=trace_payload["cached_tokens"],
                thinking_tokens=trace_payload["thinking_tokens"],
                total_tokens=trace_payload["total_tokens"],
                tokens_available=trace_payload["tokens_available"],
                model_calls=trace_payload["model_calls"],
                retry_count=trace_payload["retry_count"],
                fallback_used=trace_payload["fallback_used"],
                estimated_cost_usd=trace_payload["estimated_cost_usd"],
                langfuse_exported=exported,
                telemetry_mode=trace_payload["telemetry_mode"],
                spans_json=json.dumps(trace_payload["spans"]),
            )
        )
    except Exception as tel_exc:
        logger.warning(f"Telemetry persistence skipped for {run_rec.id}: {tel_exc}")


async def _run_background_investigation(
    run_id: str,
    question: str,
    dataset_id: str,
    ctx: ServerAccessContext,
    clarification_answers: Dict[str, Any],
    max_rows: int,
    dialect: Optional[str],
) -> None:
    try:
        report = await run_investigation_v2(
            question=question,
            run_id=run_id,
            clarification_answers=clarification_answers,
            access_context=ctx.to_langgraph_dict(),
            dialect=dialect,
            max_rows=max_rows,
        )
        async with AsyncSessionLocal() as db:
            from app.database.session import set_rls_workspace_context
            await set_rls_workspace_context(db, ctx.workspace_id)
            # Recheck authorization before persisting final completion
            still_authorized = True
            try:
                live_ctx = await build_server_access_context(
                    db, user_id=ctx.user_id, workspace_id=ctx.workspace_id, session_id=ctx.session_id
                )
                if not live_ctx.has_permission(Permission.INVESTIGATION_CREATE) or not live_ctx.has_dataset_access(
                    dataset_id, require_query=True
                ):
                    still_authorized = False
            except Exception:
                still_authorized = False

            res = await db.execute(select(InvestigationRun).where(InvestigationRun.id == run_id))
            run_rec = res.scalar_one_or_none()
            if run_rec:
                if not still_authorized:
                    run_rec.status = RunStatus.DENIED.value
                    run_rec.execution_completeness = "permission_revoked"
                else:
                    if run_rec.status == RunStatus.CANCELLED.value:
                        report["status"] = RunStatus.CANCELLED.value
                        report["execution_completeness"] = "cancelled"
                    await _persist_report(db, run_rec, report)
                await db.commit()
    except Exception as exc:
        logger.error(f"Background investigation {run_id} failed: {exc}", exc_info=True)
        async with AsyncSessionLocal() as db:
            res = await db.execute(select(InvestigationRun).where(InvestigationRun.id == run_id))
            run_rec = res.scalar_one_or_none()
            if run_rec:
                run_rec.status = RunStatus.FAILED.value
                run_rec.report_json = json.dumps({"run_id": run_id, "status": "failed", "errors": [str(exc)]})
                await db.commit()
    finally:
        _ACTIVE_TASKS.pop(run_id, None)


async def _get_workspace_run(db: AsyncSession, run_id: str, ctx: ServerAccessContext) -> InvestigationRun:
    res = await db.execute(
        select(InvestigationRun).where(
            InvestigationRun.id == run_id,
            InvestigationRun.workspace_id == ctx.workspace_id,
        )
    )
    run_rec = res.scalar_one_or_none()
    if not run_rec:
        await record_security_event(
            db,
            principal_id=ctx.user_id,
            workspace_id=ctx.workspace_id,
            action="investigation:access_denied_or_not_found",
            resource_type="investigation_run",
            resource_id=run_id,
            verdict="deny",
            denial_reason="not_found_in_workspace",
        )
        await db.commit()
        raise HTTPException(status_code=404, detail=f"Investigation '{run_id}' not found.")
    return run_rec


@router.post("", summary="Create and Execute Investigation")
async def create_investigation(
    req: CreateInvestigationRequest,
    ctx: ServerAccessContext = Depends(require_permission(Permission.INVESTIGATION_CREATE)),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    settings = get_settings()
    rate_limiter.check_and_consume(
        f"inv:{ctx.user_id}:{ctx.workspace_id}",
        limit=settings.RATE_LIMIT_INVESTIGATIONS_PER_MIN,
    )
    if not ctx.has_dataset_access(req.dataset_id, require_query=True):
        await record_security_event(
            db,
            principal_id=ctx.user_id,
            workspace_id=ctx.workspace_id,
            action="investigation:create",
            resource_type="dataset",
            resource_id=req.dataset_id,
            verdict="deny",
            denial_reason="unauthorized_dataset",
        )
        await db.commit()
        raise HTTPException(status_code=403, detail=f"Dataset '{req.dataset_id}' query access denied.")

    run_id = f"run_{uuid.uuid4().hex[:12]}"
    target_dialect = req.dialect or settings.active_dialect

    run_rec = InvestigationRun(
        id=run_id,
        workspace_id=ctx.workspace_id,
        owner_user_id=ctx.user_id,
        question=req.question,
        status=RunStatus.RUNNING.value if req.background else RunStatus.ACCEPTED.value,
        dialect=target_dialect,
    )
    db.add(run_rec)
    await record_security_event(
        db,
        principal_id=ctx.user_id,
        workspace_id=ctx.workspace_id,
        action="investigation:create",
        resource_type="investigation_run",
        resource_id=run_id,
        run_id=run_id,
        verdict="allow",
    )
    await db.commit()

    if req.background:
        task = asyncio.create_task(
            _run_background_investigation(
                run_id, req.question, req.dataset_id, ctx, req.clarification_answers, req.max_rows, target_dialect
            )
        )
        _ACTIVE_TASKS[run_id] = task
        return {"run_id": run_id, "status": RunStatus.RUNNING.value, "dialect": target_dialect, "workspace_id": ctx.workspace_id}

    report = await run_investigation_v2(
        question=req.question,
        run_id=run_id,
        clarification_answers=req.clarification_answers,
        access_context=ctx.to_langgraph_dict(),
        dialect=target_dialect,
        max_rows=req.max_rows,
    )
    from app.database.session import set_rls_workspace_context
    await set_rls_workspace_context(db, ctx.workspace_id)
    await _persist_report(db, run_rec, report)
    await db.commit()
    return report


@router.get("", summary="List Recent Workspace Investigations")
async def list_investigations(
    limit: int = 20,
    ctx: ServerAccessContext = Depends(require_permission(Permission.INVESTIGATION_READ)),
    db: AsyncSession = Depends(get_db),
) -> List[Dict[str, Any]]:
    res = await db.execute(
        select(InvestigationRun)
        .where(InvestigationRun.workspace_id == ctx.workspace_id)
        .order_by(InvestigationRun.created_at.desc())
        .limit(min(max(limit, 1), 100))
    )
    runs = res.scalars().all()
    return [
        {
            "run_id": r.id,
            "workspace_id": r.workspace_id,
            "owner_user_id": r.owner_user_id,
            "question": r.question,
            "status": r.status,
            "execution_completeness": r.execution_completeness,
            "dialect": r.dialect,
            "dataset_version": r.dataset_version,
            "catalog_version": r.catalog_version,
            "total_duration_ms": r.total_duration_ms,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in runs
    ]


@router.get("/{run_id}", summary="Retrieve Investigation Status")
async def get_investigation_status(
    run_id: str,
    ctx: ServerAccessContext = Depends(require_permission(Permission.INVESTIGATION_READ)),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    run_rec = await _get_workspace_run(db, run_id, ctx)
    report = json.loads(run_rec.report_json) if run_rec.report_json else {}
    return {
        "run_id": run_rec.id,
        "workspace_id": run_rec.workspace_id,
        "question": run_rec.question,
        "status": run_rec.status,
        "execution_completeness": run_rec.execution_completeness,
        "dialect": run_rec.dialect,
        "dataset_version": run_rec.dataset_version,
        "catalog_version": run_rec.catalog_version,
        "total_duration_ms": run_rec.total_duration_ms,
        "stage_telemetry": report.get("stage_telemetry", []),
    }


@router.post("/{run_id}/clarify", summary="Submit Clarification for Investigation")
async def clarify_investigation(
    run_id: str,
    req: ClarifyInvestigationRequest,
    ctx: ServerAccessContext = Depends(require_permission(Permission.INVESTIGATION_CREATE)),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    run_rec = await _get_workspace_run(db, run_id, ctx)
    if run_rec.status != RunStatus.NEEDS_CLARIFICATION.value:
        raise HTTPException(status_code=409, detail=f"Investigation '{run_id}' is in status '{run_rec.status}', not 'needs_clarification'.")

    report = await run_investigation_v2(
        question=run_rec.question,
        run_id=run_id,
        clarification_answers=req.clarification_answers,
        access_context=ctx.to_langgraph_dict(),
        dialect=run_rec.dialect,
    )
    await _persist_report(db, run_rec, report)
    await db.commit()
    return report


@router.get("/{run_id}/result", summary="Retrieve Complete Investigation Report")
async def get_investigation_result(
    run_id: str,
    ctx: ServerAccessContext = Depends(require_permission(Permission.INVESTIGATION_READ)),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    run_rec = await _get_workspace_run(db, run_id, ctx)
    if not run_rec.report_json:
        return {"run_id": run_rec.id, "status": run_rec.status}
    report = json.loads(run_rec.report_json)
    if not ctx.has_permission(Permission.SQL_INSPECT):
        report["generated_sql"] = None
        if isinstance(report.get("step_results"), dict):
            for s in report["step_results"].values():
                s["sql"] = "[RESTRICTED]"
    return report


@router.get("/{run_id}/plan", summary="Retrieve Investigation Plan")
async def get_investigation_plan(
    run_id: str,
    ctx: ServerAccessContext = Depends(require_permission(Permission.INVESTIGATION_READ)),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    run_rec = await _get_workspace_run(db, run_id, ctx)
    return {"run_id": run_rec.id, "plan": json.loads(run_rec.plan_json) if run_rec.plan_json else None}


@router.get("/{run_id}/steps", summary="Retrieve Investigation Step Results")
async def get_investigation_steps(
    run_id: str,
    ctx: ServerAccessContext = Depends(require_permission(Permission.SQL_INSPECT)),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    await _get_workspace_run(db, run_id, ctx)
    res = await db.execute(select(InvestigationStepRecord).where(InvestigationStepRecord.run_id == run_id))
    steps = res.scalars().all()
    return {
        "run_id": run_id,
        "steps": [json.loads(s.result_json) if s.result_json else {"step_id": s.step_id, "status": s.status} for s in steps],
    }


@router.get("/{run_id}/evidence", summary="Retrieve Investigation Evidence Records")
async def get_investigation_evidence(
    run_id: str,
    ctx: ServerAccessContext = Depends(require_permission(Permission.EVIDENCE_READ)),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    await _get_workspace_run(db, run_id, ctx)
    res = await db.execute(select(InvestigationEvidenceRecord).where(InvestigationEvidenceRecord.run_id == run_id))
    evs = res.scalars().all()
    await record_security_event(
        db,
        principal_id=ctx.user_id,
        workspace_id=ctx.workspace_id,
        action="evidence:read",
        resource_type="investigation_run",
        resource_id=run_id,
        run_id=run_id,
        verdict="allow",
    )
    await db.commit()
    return {
        "run_id": run_id,
        "evidence": [json.loads(e.evidence_json) for e in evs],
    }


@router.post("/{run_id}/cancel", summary="Cancel Running Investigation")
async def cancel_investigation(
    run_id: str,
    ctx: ServerAccessContext = Depends(require_permission(Permission.INVESTIGATION_CANCEL)),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    run_rec = await _get_workspace_run(db, run_id, ctx)
    if ctx.role != "admin" and run_rec.owner_user_id != ctx.user_id:
        await record_security_event(
            db,
            principal_id=ctx.user_id,
            workspace_id=ctx.workspace_id,
            action="investigation:cancel",
            resource_type="investigation_run",
            resource_id=run_id,
            run_id=run_id,
            verdict="deny",
            denial_reason="non_owner_cancellation_denied",
        )
        await db.commit()
        raise HTTPException(status_code=403, detail="Only the run owner or workspace administrator can cancel this investigation.")

    current = RunStatus(run_rec.status)
    if not validate_transition(current, RunStatus.CANCELLED):
        return {"run_id": run_id, "status": run_rec.status, "cancelled": False, "message": f"Run already in terminal state '{run_rec.status}'."}

    db_cancelled = cancel_run_token(run_id)
    run_rec.status = RunStatus.CANCELLED.value
    run_rec.execution_completeness = "cancelled"
    await record_security_event(
        db,
        principal_id=ctx.user_id,
        workspace_id=ctx.workspace_id,
        action="investigation:cancel",
        resource_type="investigation_run",
        resource_id=run_id,
        run_id=run_id,
        verdict="allow",
    )
    await db.commit()
    return {"run_id": run_id, "status": RunStatus.CANCELLED.value, "cancelled": True, "active_db_cancelled": db_cancelled}


@router.post("/{run_id}/export/{fmt}", summary="Export Investigation Report (CSV or PDF)")
async def export_investigation_report(
    run_id: str,
    fmt: str,
    ctx: ServerAccessContext = Depends(require_permission(Permission.REPORT_EXPORT)),
    db: AsyncSession = Depends(get_db),
):
    if not ctx.has_dataset_access("olist_brazilian_ecommerce", require_export=True):
        raise HTTPException(status_code=403, detail="Export permission denied for dataset.")

    run_rec = await _get_workspace_run(db, run_id, ctx)
    if not run_rec.report_json:
        raise HTTPException(status_code=404, detail=f"Completed investigation '{run_id}' not found.")

    report = json.loads(run_rec.report_json)
    await record_security_event(
        db,
        principal_id=ctx.user_id,
        workspace_id=ctx.workspace_id,
        action=f"report:export:{fmt.lower()}",
        resource_type="investigation_run",
        resource_id=run_id,
        run_id=run_id,
        verdict="allow",
    )
    await db.commit()

    fmt_l = fmt.lower()
    if fmt_l == "csv":
        csv_bytes = report_export_service.generate_csv(
            records=report.get("records", []),
            columns=report.get("columns", []),
        )
        return Response(
            content=csv_bytes,
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="aurora_investigation_{run_id}.csv"'},
        )
    if fmt_l == "pdf":
        insights_obj = report.get("insights") or {}
        verified_claims = [f.get("claim", "") for f in insights_obj.get("verified_findings", [])]
        recs = insights_obj.get("business_recommendations", [])
        meta_line = (
            f"Run ID: {run_id} | Workspace: {ctx.workspace_slug} | Dataset v{run_rec.dataset_version} | "
            f"Catalog v{run_rec.catalog_version} | Completeness: {report.get('execution_completeness')}"
        )
        pdf_bytes = report_export_service.generate_pdf_report(
            {
                "question": report.get("original_question", ""),
                "generated_sql": report.get("generated_sql", "") if ctx.has_permission(Permission.SQL_INSPECT) else "[RESTRICTED]",
                "direct_answer": f"{report.get('direct_answer', '')}\n\n[{meta_line}]",
                "key_insights": verified_claims,
                "business_implications": recs,
                "trends_and_patterns": "; ".join(insights_obj.get("statistical_observations", [])),
                "anomalies": [],
                "records": report.get("records", []),
                "columns": report.get("columns", []),
            }
        )
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="aurora_investigation_{run_id}.pdf"'},
        )
    raise HTTPException(status_code=400, detail="Unsupported export format. Use 'csv' or 'pdf'.")
