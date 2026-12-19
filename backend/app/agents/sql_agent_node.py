import time
from typing import Any, Dict
from app.agents.state import AuroraAgentState
from app.services.sql_agent import sql_agent
from app.utils.logger import logger


async def sql_agent_node(state: AuroraAgentState) -> Dict[str, Any]:
    """
    SQL Agent Node:
    Translates natural-language business question into verified SQLite SQL,
    validates safety using SQLGlot (read-only, AST checks), and executes
    against the Olist database with bounded self-correction.
    """
    start_time = time.time()
    user_question = state.get("user_question") or state.get("query", "")
    traces = list(state.get("traces", []))
    errors = list(state.get("errors", []))
    max_rows = state.get("max_rows", 500)

    logger.info(f"[SQL Agent] Generating and executing SQL for question: '{user_question}'")

    try:
        sql_result = await sql_agent.ask(question=user_question, max_rows=max_rows)
        status = sql_result.get("status", "error")
        generated_sql = sql_result.get("sql", "")
        records = sql_result.get("records", [])
        columns = sql_result.get("columns", [])
        row_count = len(records)
        execution_time_ms = sql_result.get("execution_time_ms", 0.0)
        generation_time_ms = sql_result.get("generation_time_ms", 0.0)

        if status == "error":
            err_msg = sql_result.get("error", "Unknown SQL execution failure.")
            errors.append(f"SQL Error: {err_msg}")
            thought = f"SQL execution or safety validation rejected query: {err_msg}"
            action = f"Failed to execute query after bounded correction attempts."
            obs = f"Error: {err_msg} | SQL: {generated_sql}"
        else:
            dialect_label = "PostgreSQL" if sql_result.get("dialect") == "postgresql" else "SQLite"
            thought = (
                f"Successfully synthesized and validated read-only {dialect_label} SQL adhering to Olist business rules. "
                f"Generated in {generation_time_ms}ms, executed in {execution_time_ms}ms."
            )
            action = f"Executed read-only {dialect_label} query returning {row_count} rows across {len(columns)} columns."
            obs = f"SQL: {generated_sql} | Rows: {row_count}"

    except Exception as e:
        logger.error(f"[SQL Agent] Unhandled error during SQL generation/execution: {e}", exc_info=True)
        errors.append(f"SQL Agent Exception: {str(e)}")
        generated_sql = ""
        records = []
        columns = []
        row_count = 0
        thought = f"Unhandled exception encountered in SQL Agent: {str(e)}"
        action = "Aborted SQL generation due to internal exception."
        obs = f"Exception: {str(e)}"

    duration_ms = round((time.time() - start_time) * 1000, 2)
    step_trace = {
        "step_number": 2,
        "agent_role": "sql_agent",
        "thought_process": thought,
        "action_taken": action,
        "observation_data": obs,
        "execution_time_ms": duration_ms,
    }
    traces.append(step_trace)

    return {
        "generated_sql": generated_sql,
        "query_results": records,
        "columns": columns,
        "row_count": row_count,
        "current_step": 2,
        "traces": traces,
        "errors": errors,
        "gemini_used": True,
    }

