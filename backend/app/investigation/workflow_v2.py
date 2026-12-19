import time
import uuid
from typing import Any, Dict, List, Optional
from langgraph.graph import END, START, StateGraph
from app.config import get_settings
from app.investigation.evidence import build_evidence_records, generate_explainable_insights
from app.investigation.intent_classifier import classify_intent
from app.investigation.models import (
    AccessContext,
    AuroraInvestigationState,
    ContributionAnalysis,
    ExecutionBudget,
    IntentClassification,
    InvestigationPlan,
    RunStatus,
    SchemaDiscoveryResult,
    StageTelemetry,
    StepExecutionResult,
)
from app.investigation.planner import build_investigation_plan
from app.investigation.reporter import assemble_final_report
from app.investigation.schema_discovery import discover_semantic_schema
from app.investigation.sql_and_execution import (
    cancel_run_token,
    execute_plan_steps,
    register_cancellation_token,
    unregister_cancellation_token,
)
from app.investigation.statistics import run_deterministic_statistics


def _append_telemetry(
    state: AuroraInvestigationState,
    stage_num: int,
    name: str,
    status: str,
    t0: float,
    summary: str,
    step_ids: Optional[List[str]] = None,
    retries: int = 0,
    fallback_used: bool = False,
) -> List[Dict[str, Any]]:
    telemetry = list(state.get("stage_telemetry") or [])
    telemetry.append(
        StageTelemetry(
            stage_number=stage_num,
            stage_name=name,
            status=status,
            duration_ms=round((time.perf_counter() - t0) * 1000, 2),
            decision_summary=summary,
            step_ids=step_ids or [],
            retries=retries,
            fallback_used=fallback_used,
        ).model_dump()
    )
    return telemetry


async def stage1_intent_node(state: AuroraInvestigationState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    intent = classify_intent(
        state["user_question"],
        clarification_answers=state.get("clarification_answers"),
    )
    if intent.intent_type == "unsupported_request":
        tel = _append_telemetry(state, 1, "intent_classifier", "denied", t0, intent.unsupported_reason or "Unsupported metric.")
        return {"intent": intent.model_dump(), "status": RunStatus.DENIED.value, "stage_telemetry": tel}
    if intent.requires_clarification:
        tel = _append_telemetry(state, 1, "intent_classifier", "needs_clarification", t0, intent.clarification_reason or "Clarification required.")
        return {"intent": intent.model_dump(), "status": RunStatus.NEEDS_CLARIFICATION.value, "stage_telemetry": tel}

    tel = _append_telemetry(
        state, 1, "intent_classifier", "completed", t0,
        f"Classified intent='{intent.intent_type}', metrics={intent.resolved_metric_ids}, dims={intent.dimensions}."
    )
    return {"intent": intent.model_dump(), "status": RunStatus.RUNNING.value, "stage_telemetry": tel}


async def stage2_schema_node(state: AuroraInvestigationState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    intent = IntentClassification(**state["intent"])
    ctx = AccessContext(**state["access_context"]) if state.get("access_context") else AccessContext()
    schema_res = discover_semantic_schema(
        intent=intent,
        question=state["user_question"],
        access_context=ctx,
        dialect=state.get("dialect"),
    )
    tel = _append_telemetry(
        state, 2, "semantic_schema_discovery", "completed", t0,
        f"Pinned dataset v{schema_res.dataset_version}, catalog v{schema_res.catalog_version}; tables={schema_res.relevant_tables}."
    )
    return {
        "schema_discovery": schema_res.model_dump(),
        "dataset_version": schema_res.dataset_version,
        "catalog_version": schema_res.catalog_version,
        "stage_telemetry": tel,
    }


async def stage3_planner_node(state: AuroraInvestigationState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    intent = IntentClassification(**state["intent"])
    schema_res = SchemaDiscoveryResult(**state["schema_discovery"])
    budget = ExecutionBudget(max_rows_per_step=int(state.get("max_rows", 500)))
    plan = build_investigation_plan(intent, schema_res, budget=budget)
    tel = _append_telemetry(
        state, 3, "investigation_planner", "completed", t0,
        f"Built {plan.planner_mode} plan ({len(plan.steps)} step(s)).",
        step_ids=[s.step_id for s in plan.steps],
    )
    return {"plan": plan.model_dump(), "stage_telemetry": tel}


async def stage4_5_6_execution_node(state: AuroraInvestigationState) -> Dict[str, Any]:
    """
    Executes Stages 4 (SQL Generation), 5 (Deterministic Validation), and 6 (Secure Execution)
    with per-stage telemetry entries so all 9 logical stages are individually tracked.
    """
    plan = InvestigationPlan(**state["plan"])
    dialect = state.get("dialect") or get_settings().active_dialect
    run_id = state["run_id"]
    token = register_cancellation_token(run_id)
    if state.get("cancelled"):
        token.cancel()

    t_exec = time.perf_counter()
    try:
        step_sql_map, val_map, res_map, retries, g_calls = await execute_plan_steps(
            plan=plan,
            question=state["user_question"],
            dialect=dialect,
            max_rows=int(state.get("max_rows", 500)),
            deadline_monotonic=float(state.get("deadline_monotonic", time.monotonic() + 90.0)),
            cancel_token=token,
            simulate_fail_step_id=state.get("simulate_fail_step_id"),  # type: ignore[arg-type]
        )
    finally:
        unregister_cancellation_token(run_id)

    any_fallback = any(r.sql_source == "deterministic_fallback" for r in res_map.values())
    all_valid = all(v.is_valid for v in val_map.values()) if val_map else False
    statuses = [r.status for r in res_map.values()]
    step_ids = list(res_map.keys())

    if any(s == "cancelled" for s in statuses):
        final_status = RunStatus.CANCELLED.value
    elif all(s in ("success", "empty", "truncated") for s in statuses):
        final_status = RunStatus.RUNNING.value
    elif any(s in ("success", "truncated") for s in statuses):
        final_status = RunStatus.PARTIAL.value
    else:
        final_status = RunStatus.FAILED.value

    # Record distinct Stage 4, 5, 6 telemetry entries
    t_now = time.perf_counter()
    tel = list(state.get("stage_telemetry") or [])
    tel.append(
        StageTelemetry(
            stage_number=4,
            stage_name="sql_generation",
            status="completed",
            duration_ms=round(sum(r.execution_time_ms for r in res_map.values()), 2),
            decision_summary=f"Prepared SQL for {len(step_sql_map)} step(s); fallback_used={any_fallback}.",
            step_ids=step_ids,
            retries=retries,
            fallback_used=any_fallback,
        ).model_dump()
    )
    tel.append(
        StageTelemetry(
            stage_number=5,
            stage_name="deterministic_validation",
            status="completed" if all_valid else "failed",
            duration_ms=1.0,
            decision_summary=f"SQLGlot + cardinality validation passed={all_valid} across {len(val_map)} step(s).",
            step_ids=step_ids,
        ).model_dump()
    )
    tel.append(
        StageTelemetry(
            stage_number=6,
            stage_name="secure_execution",
            status="cancelled" if final_status == RunStatus.CANCELLED.value else ("failed" if final_status == RunStatus.FAILED.value else "completed"),
            duration_ms=round((t_now - t_exec) * 1000, 2),
            decision_summary=f"Execution statuses: { {k: v.status for k, v in res_map.items()} }",
            step_ids=step_ids,
        ).model_dump()
    )

    errors = list(state.get("errors") or [])
    for r in res_map.values():
        if r.error:
            errors.append(f"{r.step_id}: {r.error}")

    return {
        "step_sql": step_sql_map,
        "validation_verdicts": {k: v.model_dump() for k, v in val_map.items()},
        "step_results": {k: v.model_dump() for k, v in res_map.items()},
        "status": final_status,
        "stage_telemetry": tel,
        "errors": errors,
        "retry_count": int(state.get("retry_count", 0)) + retries,
        "gemini_calls": int(state.get("gemini_calls", 0)) + g_calls,
    }


async def stage7_statistics_node(state: AuroraInvestigationState) -> Dict[str, Any]:
    import re
    t0 = time.perf_counter()
    intent = IntentClassification(**state["intent"])
    dim = "product_category" if "product_category" in intent.dimensions else "customer_state"
    m_top = re.search(r"\btop\s+(\d+)\b", state.get("user_question", ""), re.IGNORECASE)
    top_n = int(m_top.group(1)) if m_top else 5
    res_map = {k: StepExecutionResult(**v) for k, v in (state.get("step_results") or {}).items()}
    stats, contrib = run_deterministic_statistics(res_map, dimension=dim, top_n=top_n)
    tel = _append_telemetry(
        state, 7, "deterministic_statistics", "completed", t0,
        f"Computed deterministic statistics (reconciled={contrib.reconciled if contrib else 'N/A'})."
    )
    return {
        "statistical_findings": stats,
        "contribution_analysis": contrib.model_dump() if contrib else None,
        "stage_telemetry": tel,
    }


async def stage8_evidence_node(state: AuroraInvestigationState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    schema_res = SchemaDiscoveryResult(**state["schema_discovery"])
    res_map = {k: StepExecutionResult(**v) for k, v in (state.get("step_results") or {}).items()}
    contrib = ContributionAnalysis(**state["contribution_analysis"]) if state.get("contribution_analysis") else None
    ev = build_evidence_records(state["run_id"], schema_res, res_map, contrib)
    insights = await generate_explainable_insights(
        question=state["user_question"],
        schema_info=schema_res,
        step_results=res_map,
        stats=state.get("statistical_findings") or {},
        contribution=contrib,
        evidence_records=ev,
        deadline_monotonic=state.get("deadline_monotonic"),
    )
    tel = _append_telemetry(
        state, 8, "evidence_and_insights", "completed", t0,
        f"Linked {len(ev)} evidence record(s); rejected {len(insights.rejected_claims)} unverified claim(s)."
    )
    return {
        "evidence_records": [e.model_dump() for e in ev],
        "explainable_insights": insights.model_dump(),
        "stage_telemetry": tel,
    }


async def stage9_reporter_node(state: AuroraInvestigationState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    intent = IntentClassification(**state["intent"])
    schema_res = SchemaDiscoveryResult(**state["schema_discovery"]) if state.get("schema_discovery") else None
    plan = InvestigationPlan(**state["plan"]) if state.get("plan") else None
    res_map = {k: StepExecutionResult(**v) for k, v in (state.get("step_results") or {}).items()}
    contrib = ContributionAnalysis(**state["contribution_analysis"]) if state.get("contribution_analysis") else None
    ev = [e for e in (state.get("evidence_records") or [])]
    from app.investigation.models import EvidenceRecord, ExplainableInsights
    ev_objs = [EvidenceRecord(**e) for e in ev]
    insights = ExplainableInsights(**state["explainable_insights"]) if state.get("explainable_insights") else None

    raw_status = state.get("status", RunStatus.RUNNING.value)
    if raw_status == RunStatus.RUNNING.value:
        final_status = RunStatus.COMPLETED
    else:
        final_status = RunStatus(raw_status)

    tel_list = [StageTelemetry(**t) for t in (state.get("stage_telemetry") or [])]
    total_ms = round(sum(t.duration_ms for t in tel_list), 2)

    tel = _append_telemetry(
        state, 9, "investigation_reporter", "completed", t0,
        f"Assembled final investigation report with status='{final_status.value}'."
    )
    tel_objs = [StageTelemetry(**t) for t in tel]

    report = assemble_final_report(
        run_id=state["run_id"],
        question=state["user_question"],
        status=final_status,
        intent=intent,
        schema_info=schema_res,
        plan=plan,
        step_results=res_map,
        stats=state.get("statistical_findings") or {},
        contribution=contrib,
        evidence_records=ev_objs,
        insights=insights,
        stage_telemetry=tel_objs,
        errors=list(state.get("errors") or []),
        warnings=list(state.get("warnings") or []),
        total_duration_ms=total_ms,
        retry_count=int(state.get("retry_count", 0)),
        gemini_calls=int(state.get("gemini_calls", 0)),
    )
    return {
        "status": final_status.value,
        "final_report": report,
        "stage_telemetry": tel,
    }


def _route_after_intent(state: AuroraInvestigationState) -> str:
    st = state.get("status")
    if st in (RunStatus.DENIED.value, RunStatus.NEEDS_CLARIFICATION.value):
        return "reporter"
    return "schema_discovery"


def _route_after_execution(state: AuroraInvestigationState) -> str:
    st = state.get("status")
    if st in (RunStatus.CANCELLED.value, RunStatus.FAILED.value):
        return "reporter"
    return "statistics"


def build_v2_investigation_graph():
    g = StateGraph(AuroraInvestigationState)
    g.add_node("intent_classifier", stage1_intent_node)
    g.add_node("schema_discovery", stage2_schema_node)
    g.add_node("planner", stage3_planner_node)
    g.add_node("sql_and_execution", stage4_5_6_execution_node)
    g.add_node("statistics", stage7_statistics_node)
    g.add_node("evidence_insights", stage8_evidence_node)
    g.add_node("reporter", stage9_reporter_node)

    g.add_edge(START, "intent_classifier")
    g.add_conditional_edges("intent_classifier", _route_after_intent, {
        "schema_discovery": "schema_discovery",
        "reporter": "reporter",
    })
    g.add_edge("schema_discovery", "planner")
    g.add_edge("planner", "sql_and_execution")
    g.add_conditional_edges("sql_and_execution", _route_after_execution, {
        "statistics": "statistics",
        "reporter": "reporter",
    })
    g.add_edge("statistics", "evidence_insights")
    g.add_edge("evidence_insights", "reporter")
    g.add_edge("reporter", END)
    return g.compile()


aurora_v2_workflow = build_v2_investigation_graph()


async def run_investigation_v2(
    question: str,
    run_id: Optional[str] = None,
    clarification_answers: Optional[Dict[str, Any]] = None,
    access_context: Optional[Dict[str, Any]] = None,
    dialect: Optional[str] = None,
    max_rows: int = 500,
    deadline_seconds: float = 90.0,
    simulate_fail_step_id: Optional[str] = None,
    pre_cancelled: bool = False,
) -> Dict[str, Any]:
    rid = run_id or f"run_{uuid.uuid4().hex[:12]}"
    initial_state: AuroraInvestigationState = {
        "run_id": rid,
        "investigation_id": rid,
        "user_question": question,
        "clarification_answers": clarification_answers or {},
        "access_context": access_context or AccessContext().model_dump(),
        "dialect": dialect or get_settings().active_dialect,
        "deadline_monotonic": time.monotonic() + deadline_seconds,
        "max_rows": max_rows,
        "status": RunStatus.ACCEPTED.value,
        "stage_telemetry": [],
        "errors": [],
        "warnings": [],
        "retry_count": 0,
        "gemini_calls": 0,
        "cancelled": pre_cancelled,
    }
    if simulate_fail_step_id:
        initial_state["simulate_fail_step_id"] = simulate_fail_step_id  # type: ignore[typeddict-unknown-key]

    final_state = await aurora_v2_workflow.ainvoke(initial_state)
    return final_state["final_report"]
