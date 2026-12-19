import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import psycopg
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parent.parent.parent.parent
BACKEND_DIR = ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings
get_settings.cache_clear()

from app.main import app
from app.services.sql_validator import sql_validator

OUT_PATH = Path(__file__).resolve().parent / "pg_langgraph_eval_results.json"

QUESTIONS = [
    {
        "id": "PG-Q1",
        "question": "How many orders are in the dataset?",
        "ref_sql": "SELECT COUNT(*) AS total_orders FROM orders",
    },
    {
        "id": "PG-Q2",
        "question": "What is the total merchandise revenue?",
        "ref_sql": "SELECT ROUND(SUM(price)::numeric, 2) AS total_merchandise_revenue FROM order_items",
    },
    {
        "id": "PG-Q3",
        "question": "What is the total payment volume?",
        "ref_sql": "SELECT ROUND(SUM(payment_value)::numeric, 2) AS total_payment_volume FROM order_payments",
    },
    {
        "id": "PG-Q4",
        "question": "Which five customer states generate the highest merchandise revenue?",
        "ref_sql": (
            "SELECT c.customer_state, ROUND(SUM(oi.price)::numeric, 2) AS merchandise_revenue "
            "FROM orders o JOIN customers c ON o.customer_id = c.customer_id "
            "JOIN order_items oi ON o.order_id = oi.order_id "
            "GROUP BY c.customer_state ORDER BY merchandise_revenue DESC LIMIT 5"
        ),
    },
    {
        "id": "PG-Q5",
        "question": "Which product categories generate the highest revenue?",
        "ref_sql": (
            "SELECT COALESCE(t.product_category_name_english, p.product_category_name, 'Unknown') AS product_category, "
            "ROUND(SUM(oi.price)::numeric, 2) AS merchandise_revenue "
            "FROM order_items oi JOIN products p ON oi.product_id = p.product_id "
            "LEFT JOIN product_category_name_translation t ON p.product_category_name = t.product_category_name "
            "GROUP BY product_category ORDER BY merchandise_revenue DESC LIMIT 10"
        ),
    },
    {
        "id": "PG-Q6",
        "question": "What is the average delivery duration?",
        "ref_sql": (
            "SELECT ROUND(AVG(EXTRACT(EPOCH FROM (order_delivered_customer_date - order_purchase_timestamp)) / 86400.0)::numeric, 2) "
            "AS avg_delivery_days FROM orders WHERE order_status = 'delivered' "
            "AND order_delivered_customer_date IS NOT NULL AND order_purchase_timestamp IS NOT NULL"
        ),
    },
    {
        "id": "PG-Q7",
        "question": "What percentage of orders were canceled?",
        "ref_sql": (
            "SELECT ROUND((100.0 * SUM(CASE WHEN order_status = 'canceled' THEN 1 ELSE 0 END) / COUNT(*))::numeric, 4) "
            "AS cancellation_rate_pct FROM orders"
        ),
    },
    {
        "id": "PG-Q8",
        "question": "Show monthly order counts across the historical dataset.",
        "ref_sql": (
            "SELECT TO_CHAR(DATE_TRUNC('month', order_purchase_timestamp), 'YYYY-MM') AS order_month, "
            "COUNT(*) AS order_count FROM orders WHERE order_purchase_timestamp IS NOT NULL "
            "GROUP BY order_month ORDER BY order_month ASC"
        ),
    },
]


def run_pg_ref(sql: str):
    s = get_settings()
    dsn = s.postgres_analytics_dsn.replace("postgresql+psycopg://", "postgresql://")
    with psycopg.connect(dsn, row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            rows = []
            for r in cur.fetchall():
                rows.append({k: float(v) if hasattr(v, "as_tuple") else v for k, v in r.items()})
            return rows


def main():
    settings = get_settings()
    print(f"Active Dialect: {settings.active_dialect} | Port: {settings.POSTGRES_PORT} | Model: {settings.GEMINI_MODEL}")
    results = []
    with TestClient(app) as client:
        for item in QUESTIONS:
            ref_rows = run_pg_ref(item["ref_sql"])
            t0 = time.perf_counter()
            resp = client.post("/api/v1/agents/run", json={"query": item["question"]})
            duration_ms = round((time.perf_counter() - t0) * 1000, 2)
            body = resp.json() if resp.status_code == 200 else {"error": resp.text}

            gen_sql = body.get("generated_sql", "")
            is_valid, val_err, _ = sql_validator.validate(gen_sql, dialect="postgresql") if gen_sql else (False, "Empty SQL", None)
            actual_rows = body.get("records") or body.get("query_results") or []
            exec_ok = resp.status_code == 200 and body.get("status") == "completed" and len(actual_rows) > 0

            results.append(
                {
                    "id": item["id"],
                    "question": item["question"],
                    "http_status": resp.status_code,
                    "workflow_status": body.get("status"),
                    "generated_sql": gen_sql,
                    "validation_passed": is_valid,
                    "validation_error": val_err,
                    "execution_ok": exec_ok,
                    "gemini_used": body.get("gemini_used"),
                    "actual_row_count": len(actual_rows),
                    "actual_preview": actual_rows[:3],
                    "reference_row_count": len(ref_rows),
                    "reference_preview": ref_rows[:3],
                    "duration_ms": duration_ms,
                    "direct_answer": body.get("direct_answer"),
                }
            )
            print(
                f"[{item['id']}] http={resp.status_code} valid={is_valid} exec={exec_ok} "
                f"gemini={body.get('gemini_used')} rows={len(actual_rows)}/{len(ref_rows)} ({duration_ms} ms)"
            )

    OUT_PATH.write_text(
        json.dumps(
            {
                "evaluated_at_utc": datetime.now(timezone.utc).isoformat(),
                "active_dialect": settings.active_dialect,
                "gemini_model": settings.GEMINI_MODEL,
                "results": results,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Saved results to {OUT_PATH}")


if __name__ == "__main__":
    main()
