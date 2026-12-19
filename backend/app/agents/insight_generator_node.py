import time
from typing import Any, Dict
from app.agents.state import AuroraAgentState
from app.services.insight_generator_service import insight_generator_service
from app.utils.logger import logger


async def insight_generator_node(state: AuroraAgentState) -> Dict[str, Any]:
    """
    Insight Generator Node:
    Translates statistical results and empirical query records into high-value executive insights,
    direct answers, business implications, trajectory trends, and follow-up questions using Gemini.
    """
    start_time = time.time()
    user_question = state.get("user_question") or state.get("query", "")
    generated_sql = state.get("generated_sql", "")
    records = state.get("query_results", [])
    analysis = state.get("statistical_analysis", {})
    traces = list(state.get("traces", []))
    errors = list(state.get("errors", []))

    logger.info(f"[Insight Generator] Synthesizing business deductions for: '{user_question}'")

    # Handle fatal SQL error without hallucinating data
    if errors and not records:
        insights = {
            "direct_answer": f"Unable to retrieve data for query: {errors[0]}",
            "key_insights": [
                "SQL generation or validation rejected the request.",
                "Check database schema context and column naming.",
            ],
            "business_implications": [
                "Ensure that queried entities exist within the Olist e-commerce database.",
            ],
            "trends_and_patterns": "No data available to infer patterns.",
            "anomalies": [],
            "suggested_questions": [
                "What are the top 10 product categories by revenue?",
                "How many orders are there in the database?",
                "What is the average review score?",
            ],
        }
        thought = f"Synthesized error explanation for SQL failure: {errors[0]}"
        action = "Returned informative error guidance without fabricating data."
        obs = f"Error response generated."

    else:
        try:
            insights = await insight_generator_service.generate_insights(
                question=user_question,
                sql=generated_sql,
                records=records,
                analysis=analysis,
            )
            thought = "Successfully synthesized executive insights, direct answers, and strategic implications."
            action = f"Generated {len(insights.get('key_insights', []))} key insights and {len(insights.get('suggested_questions', []))} follow-up questions."
            obs = f"Direct answer: {insights.get('direct_answer', '')[:100]}..."
        except Exception as e:
            logger.warning(f"[Insight Generator] Exception during insight generation: {e}")
            errors.append(f"Insight Generation Warning: {str(e)}")
            insights = insight_generator_service._build_deterministic_fallback(
                question=user_question,
                records=records,
                analysis=analysis,
            )
            thought = f"Gemini insight generation failed; activated empirical fallback: {str(e)}"
            action = "Synthesized data-backed fallback insights."
            obs = f"Fallback insights generated."

    duration_ms = round((time.time() - start_time) * 1000, 2)
    step_trace = {
        "step_number": 4,
        "agent_role": "insight_generator",
        "thought_process": thought,
        "action_taken": action,
        "observation_data": obs,
        "execution_time_ms": duration_ms,
    }
    traces.append(step_trace)

    return {
        "ai_insights": insights,
        "current_step": 4,
        "traces": traces,
        "errors": errors,
        "gemini_used": True,
    }

