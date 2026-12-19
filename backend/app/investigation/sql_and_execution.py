import threading
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple
from app.investigation.models import (
    InvestigationPlan,
    PlanStep,
    StepExecutionResult,
    ValidationVerdict,
)
from app.services.sql_agent import sql_agent
from app.services.sql_executor import CancellationToken, sql_executor
from app.services.sql_validator import sql_validator

# Active cancellation registry keyed by run_id
_CANCELLATION_LOCK = threading.Lock()
_CANCELLATION_TOKENS: Dict[str, CancellationToken] = {}


def register_cancellation_token(run_id: str) -> CancellationToken:
    token = CancellationToken()
    with _CANCELLATION_LOCK:
        _CANCELLATION_TOKENS[run_id] = token
    return token


def cancel_run_token(run_id: str) -> bool:
    with _CANCELLATION_LOCK:
        token = _CANCELLATION_TOKENS.get(run_id)
        if token:
            token.cancel()
            return True
    return False


def unregister_cancellation_token(run_id: str) -> None:
    with _CANCELLATION_LOCK:
        _CANCELLATION_TOKENS.pop(run_id, None)


def _quarter_bounds(quarter_label: str) -> Tuple[str, str]:
    """Converts 'YYYY-QN' into inclusive start and exclusive end ISO timestamp strings."""
    yr_s, q_s = quarter_label.split("-Q")
    yr = int(yr_s)
    q = int(q_s)
    start_month = (q - 1) * 3 + 1
    end_yr = yr + (1 if q == 4 else 0)
    end_month = 1 if q == 4 else start_month + 3
    return f"{yr:04d}-{start_month:02d}-01 00:00:00", f"{end_yr:04d}-{end_month:02d}-01 00:00:00"


def build_step_sql(
    step: PlanStep,
    dialect: str,
    prior_results: Dict[str, StepExecutionResult],
) -> Tuple[str, Dict[str, Any]]:
    """
    Stage 4: Generates dialect-aware, parameterized SQL for structured investigation steps.
    """
    if step.step_type == "eligibility_check":
        min_m = int(step.parameters.get("min_monthly_orders", 100))
        req_m = int(step.parameters.get("required_months", 3))
        if dialect == "postgresql":
            sql = """
            WITH monthly_counts AS (
                SELECT
                    TO_CHAR(DATE_TRUNC('month', order_purchase_timestamp), 'YYYY-MM') AS ym,
                    EXTRACT(YEAR FROM order_purchase_timestamp)::int AS yr,
                    EXTRACT(QUARTER FROM order_purchase_timestamp)::int AS qtr,
                    COUNT(*) AS month_orders
                FROM orders
                WHERE order_purchase_timestamp IS NOT NULL
                GROUP BY 1, 2, 3
            )
            SELECT
                yr || '-Q' || qtr AS quarter_label,
                COUNT(*) AS months_present,
                MIN(month_orders) AS min_month_orders,
                SUM(month_orders) AS total_orders,
                CASE WHEN COUNT(*) = %(req_months)s AND MIN(month_orders) >= %(min_monthly_orders)s THEN 1 ELSE 0 END AS is_complete
            FROM monthly_counts
            GROUP BY yr, qtr
            ORDER BY yr, qtr
            """
        else:
            sql = """
            WITH monthly_counts AS (
                SELECT
                    strftime('%Y-%m', order_purchase_timestamp) AS ym,
                    CAST(strftime('%Y', order_purchase_timestamp) AS INTEGER) AS yr,
                    ((CAST(strftime('%m', order_purchase_timestamp) AS INTEGER) - 1) / 3) + 1 AS qtr,
                    COUNT(*) AS month_orders
                FROM orders
                WHERE order_purchase_timestamp IS NOT NULL
                GROUP BY 1, 2, 3
            )
            SELECT
                yr || '-Q' || qtr AS quarter_label,
                COUNT(*) AS months_present,
                MIN(month_orders) AS min_month_orders,
                SUM(month_orders) AS total_orders,
                CASE WHEN COUNT(*) = %(req_months)s AND MIN(month_orders) >= %(min_monthly_orders)s THEN 1 ELSE 0 END AS is_complete
            FROM monthly_counts
            GROUP BY yr, qtr
            ORDER BY yr, qtr
            """
        return sql.strip(), {"req_months": req_m, "min_monthly_orders": min_m}

    # Resolve comparison quarters from explicit step parameters or step_1 eligibility check
    param_quarters = step.parameters.get("quarters")
    if isinstance(param_quarters, list) and len(param_quarters) >= 2:
        q1, q2 = str(param_quarters[0]), str(param_quarters[1])
    else:
        eligible_quarters: List[str] = []
        if "step_1" in prior_results and prior_results["step_1"].status == "success":
            eligible_quarters = [
                r["quarter_label"]
                for r in prior_results["step_1"].records
                if int(r.get("is_complete", 0)) == 1
            ]
        if len(eligible_quarters) >= 2:
            q1, q2 = eligible_quarters[-2], eligible_quarters[-1]
        else:
            q1, q2 = "2018-Q1", "2018-Q2"

    q1_start, q1_end = _quarter_bounds(q1)
    q2_start, q2_end = _quarter_bounds(q2)
    params = {
        "q1_label": q1,
        "q1_start": q1_start,
        "q1_end": q1_end,
        "q2_label": q2,
        "q2_start": q2_start,
        "q2_end": q2_end,
    }

    if step.step_type == "period_totals":
        if dialect == "postgresql":
            q1_ts = "CAST(%(q1_start)s AS TIMESTAMP)"
            q1_te = "CAST(%(q1_end)s AS TIMESTAMP)"
            q2_ts = "CAST(%(q2_start)s AS TIMESTAMP)"
            q2_te = "CAST(%(q2_end)s AS TIMESTAMP)"
            rev_expr = "ROUND(SUM(oi.price)::numeric, 2)"
        else:
            q1_ts, q1_te, q2_ts, q2_te = "%(q1_start)s", "%(q1_end)s", "%(q2_start)s", "%(q2_end)s"
            rev_expr = "ROUND(SUM(oi.price), 2)"

        sql = f"""
        SELECT
            CASE
                WHEN o.order_purchase_timestamp >= {q1_ts} AND o.order_purchase_timestamp < {q1_te} THEN %(q1_label)s
                ELSE %(q2_label)s
            END AS quarter_label,
            COUNT(DISTINCT o.order_id) AS total_orders,
            {rev_expr} AS merchandise_revenue
        FROM orders o
        JOIN order_items oi ON o.order_id = oi.order_id
        WHERE (o.order_purchase_timestamp >= {q1_ts} AND o.order_purchase_timestamp < {q1_te})
           OR (o.order_purchase_timestamp >= {q2_ts} AND o.order_purchase_timestamp < {q2_te})
        GROUP BY 1
        ORDER BY 1
        """
        return sql.strip(), params

    if step.step_type == "dimension_breakdown":
        dim = step.parameters.get("dimension", "customer_state")
        if dialect == "postgresql":
            q1_ts = "CAST(%(q1_start)s AS TIMESTAMP)"
            q1_te = "CAST(%(q1_end)s AS TIMESTAMP)"
            q2_ts = "CAST(%(q2_start)s AS TIMESTAMP)"
            q2_te = "CAST(%(q2_end)s AS TIMESTAMP)"
            rev_expr = "ROUND(SUM(oi.price)::numeric, 2)"
        else:
            q1_ts, q1_te, q2_ts, q2_te = "%(q1_start)s", "%(q1_end)s", "%(q2_start)s", "%(q2_end)s"
            rev_expr = "ROUND(SUM(oi.price), 2)"

        if dim == "product_category":
            sql = f"""
            SELECT
                COALESCE(t.product_category_name_english, p.product_category_name, 'Unknown') AS dimension_value,
                CASE
                    WHEN o.order_purchase_timestamp >= {q1_ts} AND o.order_purchase_timestamp < {q1_te} THEN %(q1_label)s
                    ELSE %(q2_label)s
                END AS quarter_label,
                {rev_expr} AS merchandise_revenue
            FROM orders o
            JOIN order_items oi ON o.order_id = oi.order_id
            JOIN products p ON oi.product_id = p.product_id
            LEFT JOIN product_category_name_translation t ON p.product_category_name = t.product_category_name
            WHERE (o.order_purchase_timestamp >= {q1_ts} AND o.order_purchase_timestamp < {q1_te})
               OR (o.order_purchase_timestamp >= {q2_ts} AND o.order_purchase_timestamp < {q2_te})
            GROUP BY 1, 2
            ORDER BY 1, 2
            """
        else:
            sql = f"""
            SELECT
                COALESCE(c.customer_state, 'UNKNOWN') AS dimension_value,
                CASE
                    WHEN o.order_purchase_timestamp >= {q1_ts} AND o.order_purchase_timestamp < {q1_te} THEN %(q1_label)s
                    ELSE %(q2_label)s
                END AS quarter_label,
                {rev_expr} AS merchandise_revenue
            FROM orders o
            LEFT JOIN customers c ON o.customer_id = c.customer_id
            JOIN order_items oi ON o.order_id = oi.order_id
            WHERE (o.order_purchase_timestamp >= {q1_ts} AND o.order_purchase_timestamp < {q1_te})
               OR (o.order_purchase_timestamp >= {q2_ts} AND o.order_purchase_timestamp < {q2_te})
            GROUP BY 1, 2
            ORDER BY 1, 2
            """
        return sql.strip(), params

    raise ValueError(f"Unsupported structured step_type: {step.step_type}")


def validate_step(step: PlanStep, sql: str, dialect: str) -> ValidationVerdict:
    """Stage 5: Deterministic SQLGlot + Complexity + Result-Shape Validation."""
    ok, err, expr = sql_validator.validate(sql, dialect=dialect, enforce_cardinality_guard=True)
    errors: List[str] = []
    ref_tables: List[str] = []
    if not ok:
        errors.append(err or "SQL validation failed.")
    elif expr is not None:
        ref_tables = sql_validator.extract_referenced_tables(expr)
        ok_shape, shape_err = sql_validator.validate_complexity_and_shape(
            expr, expected_columns=step.expected_columns or None
        )
        if not ok_shape and shape_err:
            errors.append(shape_err)

    return ValidationVerdict(
        step_id=step.step_id,
        is_valid=len(errors) == 0,
        dialect=dialect,
        referenced_tables=ref_tables,
        errors=errors,
    )


async def execute_plan_steps(
    plan: InvestigationPlan,
    question: str,
    dialect: str,
    max_rows: int,
    deadline_monotonic: float,
    cancel_token: CancellationToken,
    simulate_fail_step_id: Optional[str] = None,
) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, ValidationVerdict], Dict[str, StepExecutionResult], int, int]:
    """
    Executes Stages 4, 5, and 6 across all DAG steps in the InvestigationPlan.
    Returns (step_sql_map, validation_map, results_map, total_retries, total_gemini_calls).
    """
    step_sql_map: Dict[str, Dict[str, Any]] = {}
    validation_map: Dict[str, ValidationVerdict] = {}
    results_map: Dict[str, StepExecutionResult] = {}
    total_retries = 0
    total_gemini_calls = 0

    for step in plan.steps:
        if cancel_token.is_cancelled or time.monotonic() >= deadline_monotonic:
            status_val = "cancelled" if cancel_token.is_cancelled else "timed_out"
            results_map[step.step_id] = StepExecutionResult(
                step_id=step.step_id,
                result_id=f"res_{uuid.uuid4().hex[:8]}",
                status=status_val,
                error=f"Investigation {status_val} before step '{step.step_id}'.",
                error_category=status_val,
            )
            continue

        # Check dependencies
        failed_deps = [
            d for d in step.depends_on
            if d not in results_map or results_map[d].status not in ("success", "truncated")
        ]
        if failed_deps:
            results_map[step.step_id] = StepExecutionResult(
                step_id=step.step_id,
                result_id=f"res_{uuid.uuid4().hex[:8]}",
                status="skipped_dependency",
                error=f"Skipped because upstream dependency failed/incomplete: {failed_deps}",
                error_category="dependency_failed",
            )
            continue

        # Simulated failure hook for deterministic Scenario F testing
        if simulate_fail_step_id and step.step_id == simulate_fail_step_id:
            results_map[step.step_id] = StepExecutionResult(
                step_id=step.step_id,
                result_id=f"res_{uuid.uuid4().hex[:8]}",
                status="failed",
                error=f"Simulated database failure at step '{step.step_id}'.",
                error_category="simulated_failure",
            )
            continue

        if step.step_type == "single_query":
            from app.investigation.intent_classifier import build_semantic_intent_contract
            contract = build_semantic_intent_contract(question, resolved_metrics=plan.resolved_metrics)
            res = await sql_agent.ask(question, max_rows=max_rows, dialect=dialect, semantic_contract=contract)
            total_retries += int(res.get("retry_count", 0))
            total_gemini_calls += int(res.get("gemini_calls", 0))
            sql_text = res.get("sql", "")
            step_sql_map[step.step_id] = {"sql": sql_text, "params": {}}
            verdict = validate_step(step, sql_text, dialect) if sql_text else ValidationVerdict(
                step_id=step.step_id, is_valid=False, dialect=dialect, errors=[res.get("error") or "No SQL generated."]
            )
            validation_map[step.step_id] = verdict

            if res.get("status") == "success":
                row_cnt = res.get("row_count", 0)
                st = "empty" if row_cnt == 0 else "success"
                results_map[step.step_id] = StepExecutionResult(
                    step_id=step.step_id,
                    result_id=f"res_{uuid.uuid4().hex[:8]}",
                    status=st,
                    sql=sql_text,
                    sql_source=res.get("sql_source", "gemini_generated"),
                    fallback_reason=res.get("fallback_reason"),
                    retry_count=int(res.get("retry_count", 0)),
                    correction_attempts=max(0, int(res.get("attempts", 1)) - 1),
                    columns=res.get("columns", []),
                    records=res.get("records", []),
                    row_count=row_cnt,
                    execution_time_ms=res.get("execution_time_ms", 0.0),
                )
            else:
                results_map[step.step_id] = StepExecutionResult(
                    step_id=step.step_id,
                    result_id=f"res_{uuid.uuid4().hex[:8]}",
                    status="failed",
                    sql=sql_text,
                    sql_source=res.get("sql_source", "none"),
                    fallback_reason=res.get("fallback_reason"),
                    retry_count=int(res.get("retry_count", 0)),
                    error=res.get("error"),
                    error_category="execution_error",
                )
            continue

        # Structured DAG step (eligibility_check, period_totals, dimension_breakdown)
        sql_text, params = build_step_sql(step, dialect, results_map)
        step_sql_map[step.step_id] = {"sql": sql_text, "params": params}
        verdict = validate_step(step, sql_text, dialect)
        validation_map[step.step_id] = verdict

        if not verdict.is_valid:
            results_map[step.step_id] = StepExecutionResult(
                step_id=step.step_id,
                result_id=f"res_{uuid.uuid4().hex[:8]}",
                status="failed",
                sql=sql_text,
                bound_params=params,
                sql_source="deterministic_fallback",
                error="; ".join(verdict.errors),
                error_category="validation_error",
            )
            continue

        exec_res = sql_executor.execute_query(
            sql_text, max_rows=max_rows, dialect=dialect, params=params, cancel_token=cancel_token
        )
        if exec_res["status"] == "success":
            st = "truncated" if exec_res.get("truncated") else ("empty" if exec_res["row_count"] == 0 else "success")
            results_map[step.step_id] = StepExecutionResult(
                step_id=step.step_id,
                result_id=f"res_{uuid.uuid4().hex[:8]}",
                status=st,
                sql=sql_text,
                bound_params=params,
                sql_source="deterministic_fallback",
                columns=exec_res["columns"],
                records=exec_res["records"],
                row_count=exec_res["row_count"],
                truncated=bool(exec_res.get("truncated", False)),
                execution_time_ms=exec_res["execution_time_ms"],
            )
        else:
            st = "cancelled" if exec_res["status"] == "cancelled" else (
                "timed_out" if exec_res.get("error_category") == "timeout_error" else "failed"
            )
            results_map[step.step_id] = StepExecutionResult(
                step_id=step.step_id,
                result_id=f"res_{uuid.uuid4().hex[:8]}",
                status=st,
                sql=sql_text,
                bound_params=params,
                sql_source="deterministic_fallback",
                execution_time_ms=exec_res.get("execution_time_ms", 0.0),
                error=exec_res.get("error"),
                error_category=exec_res.get("error_category"),
            )

    return step_sql_map, validation_map, results_map, total_retries, total_gemini_calls
