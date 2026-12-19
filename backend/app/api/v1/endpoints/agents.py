import json
import time
import uuid
from typing import Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.session import get_db
from app.graph.workflow import aurora_workflow
from app.models.audit import AgentExecutionTrace, AnalysisSession
from app.schemas.agent import AgentRunRequest, AgentRunResponse, TraceStep
from app.security.auth_service import require_permission
from app.security.rbac import Permission, ServerAccessContext
from app.utils.logger import logger

router = APIRouter()


@router.post("/run", response_model=AgentRunResponse, summary="Execute Autonomous Research Workflow")
async def run_agent_workflow(
    request: AgentRunRequest,
    ctx: ServerAccessContext = Depends(require_permission(Permission.INVESTIGATION_CREATE)),
    db: AsyncSession = Depends(get_db),
) -> AgentRunResponse:
    """
    Executes the multi-agent LangGraph business intelligence workflow:
    Planner -> Analyst -> Reporter
    Saves session audit logs and step traces to the SQLite database.
    """
    session_id = str(uuid.uuid4())
    start_time = time.time()

    logger.info(f"Initiating AURORA agent workflow for query: '{request.query}' [session: {session_id}]")

    # Record pending session in DB
    session_record = AnalysisSession(
        id=session_id,
        workspace_id=ctx.workspace_id,
        owner_user_id=ctx.user_id,
        query=request.query,
        dataset_name=request.dataset_name,
        status="in_progress",
    )
    db.add(session_record)
    await db.flush()

    # Initial state
    initial_state = {
        "user_question": request.query,
        "query": request.query,
        "session_id": session_id,
        "dataset_name": request.dataset_name,
        "max_rows": request.max_rows or 500,
        "plan": [],
        "current_step": 0,
        "dataset_context": {},
        "statistical_findings": [],
        "observations": [],
        "report_markdown": None,
        "traces": [],
        "errors": [],
        "error": None,
        "gemini_used": False,
    }

    try:
        final_state = await aurora_workflow.ainvoke(initial_state)
        duration_ms = round((time.time() - start_time) * 1000, 2)

        plan = final_state.get("plan", [])
        findings = final_state.get("statistical_findings", [])
        report_md = final_state.get("report_markdown", "")
        traces = final_state.get("traces", [])
        gemini_used = final_state.get("gemini_used", False)
        error = final_state.get("error")
        final_resp = final_state.get("final_response", {})

        # Persist traces to database
        for trace_data in traces:
            trace_obj = AgentExecutionTrace(
                session_id=session_id,
                step_number=trace_data.get("step_number", 0),
                agent_role=trace_data.get("agent_role", "unknown"),
                thought_process=trace_data.get("thought_process"),
                action_taken=trace_data.get("action_taken"),
                observation_data=trace_data.get("observation_data"),
                execution_time_ms=trace_data.get("execution_time_ms"),
            )
            db.add(trace_obj)

        session_record.status = "completed" if not error else "failed"
        session_record.plan_json = json.dumps(plan)
        session_record.findings_json = json.dumps(final_resp if final_resp else findings)
        session_record.report_markdown = report_md
        session_record.error_message = error
        session_record.total_execution_time_ms = duration_ms
        await db.commit()

        # Format output traces
        formatted_traces = [
            TraceStep(
                step_number=t.get("step_number", 0),
                agent_role=t.get("agent_role", ""),
                thought_process=t.get("thought_process"),
                action_taken=t.get("action_taken"),
                observation_data=t.get("observation_data"),
                execution_time_ms=t.get("execution_time_ms"),
            )
            for t in traces
        ]

        return AgentRunResponse(
            session_id=session_id,
            status=session_record.status,
            query=request.query,
            dataset_name=request.dataset_name,
            plan=plan,
            findings=findings,
            report_markdown=report_md,
            traces=formatted_traces,
            total_execution_time_ms=duration_ms,
            gemini_used=gemini_used,
            error=error,
            question=final_resp.get("question", request.query),
            generated_sql=final_resp.get("generated_sql"),
            direct_answer=final_resp.get("direct_answer"),
            key_insights=final_resp.get("key_insights", []),
            business_implications=final_resp.get("business_implications", []),
            trends_and_patterns=final_resp.get("trends_and_patterns"),
            anomalies=final_resp.get("anomalies", []),
            suggested_questions=final_resp.get("suggested_questions", []),
            statistical_summary=final_resp.get("statistical_summary", {}),
            chart_config=final_resp.get("chart_config"),
            records=final_resp.get("records", []),
            columns=final_resp.get("columns", []),
            row_count=final_resp.get("row_count", 0),
            execution_time_ms=final_resp.get("execution_time_ms", 0.0),
            generation_time_ms=final_resp.get("generation_time_ms", 0.0),
            analysis_time_ms=final_resp.get("analysis_time_ms", 0.0),
            total_time_ms=duration_ms,
        )

    except Exception as e:
        logger.error(f"Error during agent workflow execution: {e}", exc_info=True)
        session_record.status = "failed"
        session_record.error_message = str(e)
        session_record.total_execution_time_ms = round((time.time() - start_time) * 1000, 2)
        await db.commit()
        raise HTTPException(status_code=500, detail=f"Agent execution failed: {e}")


@router.get("/sessions", summary="List Historical Research Sessions")
async def list_sessions(
    limit: int = 20,
    ctx: ServerAccessContext = Depends(require_permission(Permission.INVESTIGATION_READ)),
    db: AsyncSession = Depends(get_db),
) -> List[Dict[str, Any]]:
    """Retrieves recent autonomous research sessions for the current workspace."""
    result = await db.execute(
        select(AnalysisSession)
        .where(AnalysisSession.workspace_id == ctx.workspace_id)
        .order_by(AnalysisSession.created_at.desc())
        .limit(limit)
    )
    sessions = result.scalars().all()
    return [
        {
            "id": s.id,
            "query": s.query,
            "dataset_name": s.dataset_name,
            "status": s.status,
            "total_execution_time_ms": s.total_execution_time_ms,
            "created_at": s.created_at.isoformat() if s.created_at else None,
        }
        for s in sessions
    ]


@router.get("/sessions/{session_id}", summary="Get Full Historical Session Payload")
async def get_session(
    session_id: str,
    ctx: ServerAccessContext = Depends(require_permission(Permission.INVESTIGATION_READ)),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Retrieves full cached output payload for a historical session in the current workspace."""
    result = await db.execute(
        select(AnalysisSession).where(
            AnalysisSession.id == session_id,
            AnalysisSession.workspace_id == ctx.workspace_id,
        )
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    payload = {}
    if session.findings_json:
        try:
            payload = json.loads(session.findings_json)
        except Exception:
            payload = {}

    return {
        "id": session.id,
        "query": session.query,
        "dataset_name": session.dataset_name,
        "status": session.status,
        "total_execution_time_ms": session.total_execution_time_ms,
        "created_at": session.created_at.isoformat() if session.created_at else None,
        "response": payload,
    }
