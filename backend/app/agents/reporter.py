import time
from typing import Any, Dict, List
from app.agents.state import AuroraAgentState
from app.utils.logger import logger


async def reporter_node(state: AuroraAgentState) -> Dict[str, Any]:
    """
    Synthesis & Reporter Node:
    Assembles the complete structured response (InsightResponse schema),
    generates an executive markdown report, aggregates execution metrics,
    and logs final traces.
    """
    start_time = time.time()
    user_question = state.get("user_question") or state.get("query", "")
    generated_sql = state.get("generated_sql", "")
    query_results = state.get("query_results", [])
    columns = state.get("columns", [])
    row_count = state.get("row_count", len(query_results))
    statistical_analysis = state.get("statistical_analysis", {})
    ai_insights = state.get("ai_insights", {})
    chart_config = state.get("chart_config")
    plan = state.get("plan", [])
    findings = state.get("statistical_findings", [])
    observations = state.get("observations", [])
    traces = list(state.get("traces", []))
    errors = list(state.get("errors", []))

    logger.info(f"[Reporter Agent] Assembling final executive synthesis for: '{user_question}'")

    has_fatal_error = bool(errors and not query_results)
    status_str = "error" if has_fatal_error else "success"
    primary_error = errors[0] if has_fatal_error else None

    # Step timings extraction
    generation_time_ms = 0.0
    analysis_time_ms = 0.0
    execution_time_ms = 0.0

    for t in traces:
        role = t.get("agent_role")
        duration = t.get("execution_time_ms", 0.0)
        if role == "sql_agent":
            generation_time_ms = duration
        elif role == "analyst":
            analysis_time_ms = duration
        elif role == "reporter":
            execution_time_ms = duration

    # 1. Structured Final Response dict (matches InsightResponse)
    final_response = {
        "question": user_question,
        "generated_sql": generated_sql,
        "direct_answer": ai_insights.get("direct_answer", "Analysis completed."),
        "key_insights": ai_insights.get("key_insights", []),
        "business_implications": ai_insights.get("business_implications", []),
        "trends_and_patterns": ai_insights.get("trends_and_patterns", ""),
        "anomalies": ai_insights.get("anomalies", []),
        "suggested_questions": ai_insights.get("suggested_questions", []),
        "statistical_summary": statistical_analysis,
        "chart_config": chart_config,
        "records": query_results,
        "columns": columns,
        "row_count": row_count,
        "execution_time_ms": execution_time_ms,
        "generation_time_ms": generation_time_ms,
        "analysis_time_ms": analysis_time_ms,
        "total_time_ms": round(sum(t.get("execution_time_ms", 0.0) for t in traces), 2),
        "status": status_str,
        "error": primary_error,
    }

    # 2. Markdown Report Synthesis
    report_sections = [
        f"# AURORA Executive Business Intelligence Report",
        f"**Question**: {user_question}",
        f"**Status**: `{status_str.upper()}` | **Records Analyzed**: `{row_count:,}`",
        "",
        "## Executive Summary",
        ai_insights.get("direct_answer", "No executive summary available."),
        "",
        "## Key Business Insights",
    ]

    for insight in ai_insights.get("key_insights", []):
        report_sections.append(f"- {insight}")

    if ai_insights.get("business_implications"):
        report_sections.extend([
            "",
            "## Strategic & Operational Implications",
        ])
        for imp in ai_insights.get("business_implications", []):
            report_sections.append(f"- {imp}")

    if generated_sql:
        report_sections.extend([
            "",
            "## Executed SQL Query",
            "```sql",
            generated_sql,
            "```",
        ])

    if findings:
        report_sections.extend([
            "",
            "## Empirical Statistical Findings",
        ])
        for f in findings:
            dim = f.get("dimension", "Metric Group")
            report_sections.append(f"### {dim}")
            for k, v in f.items():
                if k != "dimension":
                    report_sections.append(f"- **{k.replace('_', ' ').title()}**: `{v}`")

    if chart_config:
        report_sections.extend([
            "",
            f"## Visualization: {chart_config.get('title', 'Chart')}",
            f"- **Chart Type**: `{chart_config.get('chart_type')}`",
            f"- **Visual Elements**: {len(chart_config.get('series', []))} metric series mapped.",
        ])

    report_markdown = "\n".join(report_sections)

    duration_ms = round((time.time() - start_time) * 1000, 2)
    step_trace = {
        "step_number": 6,
        "agent_role": "reporter",
        "thought_process": "Assembled final structured insight payload and executive markdown report.",
        "action_taken": f"Compiled report ({len(report_markdown)} chars) with {len(ai_insights.get('key_insights', []))} insights.",
        "observation_data": f"Workflow completed with status: {status_str}",
        "execution_time_ms": duration_ms,
    }
    traces.append(step_trace)

    execution_metadata = {
        "total_steps": 6,
        "nodes_executed": ["planner", "sql_agent", "analyst", "insight_generator", "visualization", "reporter"],
        "total_execution_time_ms": round(sum(t.get("execution_time_ms", 0.0) for t in traces), 2),
        "row_count": row_count,
        "has_chart": chart_config is not None,
        "chart_type": chart_config.get("chart_type") if chart_config else None,
    }

    return {
        "final_response": final_response,
        "report_markdown": report_markdown,
        "execution_metadata": execution_metadata,
        "current_step": 6,
        "traces": traces,
        "error": primary_error,
    }
