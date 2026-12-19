import asyncio
import json
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent.parent
BACKEND_DIR = ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings
from app.services.sql_agent import sql_agent
from app.services.sql_validator import sql_validator

DB_PATH = BACKEND_DIR / "aurora.db"
OUT_PATH = Path(__file__).resolve().parent / "baseline_eval_results.json"

BENCHMARK_CASES = [
    {
        "id": "Q1",
        "question": "What is the total number of orders in the database?",
        "expected_metric": "total_orders",
        "reference_sql": "SELECT COUNT(*) AS total_orders FROM orders",
    },
    {
        "id": "Q2",
        "question": "Which are the top 10 product categories by total merchandise revenue?",
        "expected_metric": "revenue_by_product_category (top 10)",
        "reference_sql": (
            "SELECT COALESCE(t.product_category_name_english, p.product_category_name, 'Unknown') AS product_category, "
            "ROUND(SUM(oi.price), 2) AS merchandise_sales "
            "FROM order_items oi JOIN products p ON oi.product_id = p.product_id "
            "LEFT JOIN product_category_name_translation t ON p.product_category_name = t.product_category_name "
            "GROUP BY product_category ORDER BY merchandise_sales DESC LIMIT 10"
        ),
    },
    {
        "id": "Q3",
        "question": "Which customer states generate the highest merchandise sales?",
        "expected_metric": "revenue_by_customer_state",
        "reference_sql": (
            "SELECT c.customer_state, ROUND(SUM(oi.price), 2) AS merchandise_sales "
            "FROM orders o JOIN customers c ON o.customer_id = c.customer_id "
            "JOIN order_items oi ON o.order_id = oi.order_id "
            "GROUP BY c.customer_state ORDER BY merchandise_sales DESC LIMIT 10"
        ),
    },
    {
        "id": "Q4",
        "question": "What are the monthly order count and payment revenue trends over time?",
        "expected_metric": "monthly_revenue_trends",
        "reference_sql": (
            "WITH payments_per_order AS (SELECT order_id, SUM(payment_value) AS payment_value FROM order_payments GROUP BY order_id) "
            "SELECT strftime('%Y-%m', o.order_purchase_timestamp) AS order_month, COUNT(DISTINCT o.order_id) AS total_orders, "
            "ROUND(COALESCE(SUM(p.payment_value), 0), 2) AS payment_value "
            "FROM orders o LEFT JOIN payments_per_order p ON o.order_id = p.order_id "
            "GROUP BY order_month ORDER BY order_month ASC"
        ),
    },
    {
        "id": "Q5",
        "question": "What is the average customer review score?",
        "expected_metric": "average_customer_review_score",
        "reference_sql": "SELECT ROUND(AVG(review_score), 4) AS average_review_score FROM order_reviews",
    },
    {
        "id": "Q6",
        "question": "What percentage of orders were canceled?",
        "expected_metric": "cancellation_rate",
        "reference_sql": (
            "SELECT ROUND(100.0 * SUM(CASE WHEN order_status = 'canceled' THEN 1 ELSE 0 END) / COUNT(*), 4) AS cancellation_rate_pct "
            "FROM orders"
        ),
    },
    {
        "id": "Q7",
        "question": "What is the breakdown of payment methods by total payment value?",
        "expected_metric": "payment_method_distribution",
        "reference_sql": (
            "SELECT payment_type, COUNT(*) AS payment_rows, ROUND(SUM(payment_value), 2) AS total_payment_value "
            "FROM order_payments GROUP BY payment_type ORDER BY total_payment_value DESC"
        ),
    },
    {
        "id": "Q8",
        "question": "What is the average delivery duration in days for delivered orders?",
        "expected_metric": "average_delivery_duration",
        "reference_sql": (
            "SELECT ROUND(AVG(julianday(order_delivered_customer_date) - julianday(order_purchase_timestamp)), 2) AS average_delivery_days "
            "FROM orders WHERE order_status = 'delivered' AND order_delivered_customer_date IS NOT NULL AND order_purchase_timestamp IS NOT NULL"
        ),
    },
]


def run_reference(sql: str):
    uri = f"file:{DB_PATH.resolve().as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    rows = [dict(r) for r in conn.execute(sql).fetchall()]
    conn.close()
    return rows


async def evaluate():
    settings = get_settings()
    cases_out = []

    for case in BENCHMARK_CASES:
        expected_rows = run_reference(case["reference_sql"])
        t0 = time.perf_counter()
        agent_res = await sql_agent.ask(case["question"], max_rows=500)
        latency_ms = round((time.perf_counter() - t0) * 1000, 2)

        gen_sql = agent_res.get("sql", "")
        is_valid, val_err, _ = sql_validator.validate(gen_sql) if gen_sql else (False, "Empty SQL", None)

        exec_success = agent_res.get("status") == "success"
        err_cat = None
        if not exec_success:
            err_cat = agent_res.get("error") or "execution_error"

        cases_out.append(
            {
                "id": case["id"],
                "question": case["question"],
                "expected_metric": case["expected_metric"],
                "reference_sql": case["reference_sql"],
                "expected_result_preview": expected_rows[:3],
                "expected_row_count": len(expected_rows),
                "generated_sql": gen_sql,
                "actual_result_preview": (agent_res.get("records") or [])[:3],
                "actual_row_count": agent_res.get("row_count", 0),
                "sql_validation_passed": is_valid,
                "sql_validation_error": val_err,
                "execution_success": exec_success,
                "attempts": agent_res.get("attempts"),
                "gemini_used": agent_res.get("gemini_used"),
                "end_to_end_latency_ms": latency_ms,
                "error_category": err_cat,
            }
        )
        print(
            f"[{case['id']}] valid={is_valid} exec={exec_success} gemini={agent_res.get('gemini_used')} "
            f"rows={agent_res.get('row_count')} latency={latency_ms}ms"
        )

    payload = {
        "evaluated_at_utc": datetime.now(timezone.utc).isoformat(),
        "gemini_model": settings.GEMINI_MODEL,
        "gemini_configured": settings.is_gemini_configured,
        "total_questions": len(cases_out),
        "execution_success_count": sum(1 for c in cases_out if c["execution_success"]),
        "validation_pass_count": sum(1 for c in cases_out if c["sql_validation_passed"]),
        "results": cases_out,
    }
    OUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nSaved baseline evaluation to {OUT_PATH}")


if __name__ == "__main__":
    asyncio.run(evaluate())
