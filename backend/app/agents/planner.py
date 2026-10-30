import time
from typing import Dict, Any
from app.agents.state import AuroraAgentState
from app.services.dataset_service import dataset_service
from app.services.gemini_client import gemini_service
from app.utils.logger import logger


async def planner_node(state: AuroraAgentState) -> Dict[str, Any]:
    """
    Research Planner Node:
    Formulates a targeted analytical hypothesis and execution plan based on the query and dataset structure.
    """
    start_time = time.time()
    query = state.get("query", "")
    dataset_name = state.get("dataset_name", "sample_orders.csv")
    traces = list(state.get("traces", []))

    logger.info(f"[Planner Node] Formulating research plan for query: '{query}'")

    # Ingest summary context
    try:
        summary = dataset_service.get_summary(dataset_name)
        columns_list = [c.name for c in summary.columns]
        context = {
            "total_rows": summary.total_rows,
            "total_columns": summary.total_columns,
            "columns": columns_list,
        }
    except Exception as e:
        logger.error(f"[Planner Node] Error fetching summary context: {e}")
        context = {"total_rows": 0, "columns": []}

    gemini_used = False
    plan = []
    thought = ""

    if gemini_service.is_configured:
        prompt = f"""
You are the Lead Business Intelligence Research Architect for AURORA.
Query: "{query}"
Dataset: {dataset_name}
Rows: {context.get('total_rows')}
Columns: {', '.join(context.get('columns', []))}

Formulate a concise, high-rigor 3-4 step analytical plan to answer this business question using empirical data.
Return ONLY numbered steps (e.g. 1. ... 2. ... 3. ...).
"""
        try:
            ai_plan = await gemini_service.generate_text(
                prompt=prompt,
                system_instruction="You are an autonomous research intelligence architect producing strict numbered execution steps.",
            )
            gemini_used = True
            lines = [line.strip() for line in ai_plan.strip().split("\n") if line.strip()]
            plan = [line for line in lines if line[0].isdigit() or line.startswith("-")]
            if not plan:
                plan = lines[:4]
            thought = f"Autonomous planning generated via real Gemini model for query '{query}'."
        except Exception as e:
            logger.warning(f"[Planner Node] Gemini generation failed: {e}. Falling back to empirical analytical steps.")
            gemini_used = False

    if not plan:
        # Structured empirical research steps
        plan = [
            f"1. Profile dataset distributions and target KPIs relevant to '{query}'.",
            "2. Compute Pearson correlations and perform Scikit-Learn behavioral clustering.",
            "3. Synthesize operational conclusions and empirical business recommendations.",
        ]
        thought = (
            "Empirical research protocol activated. Note: Set GEMINI_API_KEY in backend/.env "
            "to enable real-time autonomous generative planning."
        )

    duration_ms = round((time.time() - start_time) * 1000, 2)
    step_trace = {
        "step_number": 1,
        "agent_role": "planner",
        "thought_process": thought,
        "action_taken": f"Formulated {len(plan)}-step research plan for dataset {dataset_name}",
        "observation_data": f"Plan: {'; '.join(plan)}",
        "execution_time_ms": duration_ms,
    }
    traces.append(step_trace)

    return {
        "plan": plan,
        "current_step": 1,
        "dataset_context": context,
        "traces": traces,
        "gemini_used": gemini_used or state.get("gemini_used", False),
    }
