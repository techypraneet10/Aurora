import time
from typing import Any, Dict
from app.agents.state import AuroraAgentState
from app.services.chart_service import chart_service
from app.utils.logger import logger


async def visualization_node(state: AuroraAgentState) -> Dict[str, Any]:
    """
    Visualization Agent Node:
    Infers optimal visual representation (Bar, Line, Area, Pie/Donut, KPI card)
    based on the shape, cardinality, and data types of query results.
    Produces structured Recharts-compatible chart specifications.
    """
    start_time = time.time()
    user_question = state.get("user_question") or state.get("query", "")
    records = state.get("query_results", [])
    columns = state.get("columns", [])
    analysis = state.get("statistical_analysis", {})
    traces = list(state.get("traces", []))
    errors = list(state.get("errors", []))

    logger.info(f"[Visualization Agent] Determining visual layout for {len(records)} records.")

    chart_config = None

    if records and columns:
        try:
            cfg = chart_service.generate_chart_config(
                records=records,
                columns=columns,
                question=user_question,
                analysis=analysis,
            )
            if cfg.get("chart_type") != "none":
                chart_config = cfg
                thought = f"Configured interactive '{cfg.get('chart_type')}' chart for {len(records)} data points."
                action = f"Selected chart type: {cfg.get('chart_type')} with {len(cfg.get('series', []))} series."
                obs = f"Chart title: {cfg.get('title')}"
            else:
                chart_config = None
                thought = "Data characteristics unsuitable for automatic charting."
                action = "Chart generation omitted."
                obs = "No chart rendered."
        except Exception as e:
            logger.warning(f"[Visualization Agent] Chart generation encountered exception: {e}")
            errors.append(f"Visualization Warning: {str(e)}")
            chart_config = None
            thought = f"Chart configuration failed: {str(e)}"
            action = "Handled chart error gracefully without stopping workflow."
            obs = f"Error: {str(e)}"
    else:
        thought = "Zero records available to visualize."
        action = "No visualization generated."
        obs = "No data points."

    duration_ms = round((time.time() - start_time) * 1000, 2)
    step_trace = {
        "step_number": 5,
        "agent_role": "visualization",
        "thought_process": thought,
        "action_taken": action,
        "observation_data": obs,
        "execution_time_ms": duration_ms,
    }
    traces.append(step_trace)

    return {
        "chart_config": chart_config,
        "current_step": 5,
        "traces": traces,
        "errors": errors,
    }

