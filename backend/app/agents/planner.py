import time
from typing import Any, Dict
from app.agents.state import AuroraAgentState
from app.services.gemini_client import gemini_service
from app.services.schema_service import schema_discovery_service
from app.utils.logger import logger


async def planner_node(state: AuroraAgentState) -> Dict[str, Any]:
    """
    Research Planner Node:
    Extracts the user question, retrieves the live Olist database schema and business rules context,
    and formulates an analytical research plan for downstream SQL, statistical, and insight agents.
    """
    start_time = time.time()
    user_question = state.get("user_question") or state.get("query", "")
    traces = list(state.get("traces", []))
    errors = list(state.get("errors", []))

    logger.info(f"[Planner Agent] Formulating analytical plan for question: '{user_question}'")

    # 1. Retrieve schema context from SQLite Olist database
    try:
        schema_context = schema_discovery_service.generate_schema_prompt_context()
    except Exception as e:
        logger.warning(f"[Planner Agent] Could not load schema prompt context: {e}")
        schema_context = "Olist Brazilian E-commerce schema (orders, order_items, order_payments, order_reviews, customers, products)."

    # 2. Formulate 4-step execution plan
    plan = [
        f"1. Interpret business intent and identify required Olist tables and join paths for: '{user_question}'.",
        "2. Formulate safe, read-only SQLite SQL query adhering to Olist revenue semantics and execute via SQLGlot validation.",
        "3. Compute empirical descriptive statistics, group distributions, time trends, and IQR anomalies using Pandas.",
        "4. Synthesize AI business insights via Gemini and determine optimal interactive Recharts visualization.",
    ]

    thought = f"Autonomous planning established for query: '{user_question}' using live database schema context."
    gemini_used = state.get("gemini_used", False)

    duration_ms = round((time.time() - start_time) * 1000, 2)
    step_trace = {
        "step_number": 1,
        "agent_role": "planner",
        "thought_process": thought,
        "action_taken": f"Formulated {len(plan)}-step analytical research plan with schema context.",
        "observation_data": f"Plan: {'; '.join(plan)}",
        "execution_time_ms": duration_ms,
    }
    traces.append(step_trace)

    return {
        "user_question": user_question,
        "query": user_question,
        "schema_context": schema_context,
        "plan": plan,
        "current_step": 1,
        "traces": traces,
        "errors": errors,
        "gemini_used": gemini_used,
    }
