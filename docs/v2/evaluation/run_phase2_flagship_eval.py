import json
import sys
import time
from datetime import datetime, timezone
from decimal import Decimal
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

OUT_PATH = Path(__file__).resolve().parent / "phase2_flagship_pg_results.json"

FLAGSHIP_QUESTION = (
    "Compare merchandise revenue across the last two complete calendar quarters available in the Olist dataset. "
    "Identify the five customer states that contributed most to the change and explain the findings with supporting evidence."
)


def run_pg_ref(sql: str):
    s = get_settings()
    dsn = s.postgres_analytics_dsn.replace("postgresql+psycopg://", "postgresql://")
    with psycopg.connect(dsn, row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            return [
                {k: float(v) if isinstance(v, Decimal) else v for k, v in r.items()}
                for r in cur.fetchall()
            ]


def main():
    ref_totals = run_pg_ref(
        """
        SELECT
            CASE
                WHEN o.order_purchase_timestamp >= '2018-01-01' AND o.order_purchase_timestamp < '2018-04-01' THEN '2018-Q1'
                ELSE '2018-Q2'
            END AS quarter_label,
            COUNT(DISTINCT o.order_id) AS total_orders,
            ROUND(SUM(oi.price)::numeric, 2) AS merchandise_revenue
        FROM orders o
        JOIN order_items oi ON o.order_id = oi.order_id
        WHERE o.order_purchase_timestamp >= '2018-01-01' AND o.order_purchase_timestamp < '2018-07-01'
        GROUP BY 1
        ORDER BY 1
        """
    )

    ref_states = run_pg_ref(
        """
        SELECT
            COALESCE(c.customer_state, 'UNKNOWN') AS state,
            ROUND(SUM(CASE WHEN o.order_purchase_timestamp >= '2018-01-01' AND o.order_purchase_timestamp < '2018-04-01' THEN oi.price ELSE 0 END)::numeric, 2) AS q1_rev,
            ROUND(SUM(CASE WHEN o.order_purchase_timestamp >= '2018-04-01' AND o.order_purchase_timestamp < '2018-07-01' THEN oi.price ELSE 0 END)::numeric, 2) AS q2_rev,
            ROUND(SUM(CASE WHEN o.order_purchase_timestamp >= '2018-04-01' AND o.order_purchase_timestamp < '2018-07-01' THEN oi.price ELSE -oi.price END)::numeric, 2) AS net_change
        FROM orders o
        LEFT JOIN customers c ON o.customer_id = c.customer_id
        JOIN order_items oi ON o.order_id = oi.order_id
        WHERE o.order_purchase_timestamp >= '2018-01-01' AND o.order_purchase_timestamp < '2018-07-01'
        GROUP BY 1
        ORDER BY ABS(SUM(CASE WHEN o.order_purchase_timestamp >= '2018-04-01' AND o.order_purchase_timestamp < '2018-07-01' THEN oi.price ELSE -oi.price END)) DESC
        LIMIT 5
        """
    )

    with TestClient(app) as client:
        # 1. Flagship Investigation
        t0 = time.perf_counter()
        r_flag = client.post("/api/v1/investigations", json={"question": FLAGSHIP_QUESTION})
        flag_ms = round((time.perf_counter() - t0) * 1000, 2)
        flagship = r_flag.json()

        # 2. Scenario A: Simple query
        t1 = time.perf_counter()
        r_simple = client.post("/api/v1/investigations", json={"question": "What is the total merchandise revenue?"})
        simple_ms = round((time.perf_counter() - t1) * 1000, 2)
        simple = r_simple.json()

        # 3. Scenario B: Ambiguous metric -> clarification -> clarify
        r_amb = client.post("/api/v1/investigations", json={"question": "Show our revenue performance."})
        amb = r_amb.json()
        r_clar = client.post(
            f"/api/v1/investigations/{amb['run_id']}/clarify",
            json={"clarification_answers": {"metric_choice": "merchandise_revenue", "time_window": "Full historical dataset (2016-09 to 2018-10)"}},
        )
        clar_res = r_clar.json()

        # 4. Scenario C: Unsupported metric
        r_unsup = client.post("/api/v1/investigations", json={"question": "What is the net profit margin?"})
        unsup = r_unsup.json()

        # 5. Scenario D: Category quarterly comparison
        t4 = time.perf_counter()
        r_cat = client.post(
            "/api/v1/investigations",
            json={
                "question": "Compare merchandise revenue by product category across two complete historical quarters and identify the categories contributing most to the change."
            },
        )
        cat_ms = round((time.perf_counter() - t4) * 1000, 2)
        cat = r_cat.json()

        # 6. Export CSV & PDF for Flagship
        r_csv = client.post(f"/api/v1/investigations/{flagship['run_id']}/export/csv")
        r_pdf = client.post(f"/api/v1/investigations/{flagship['run_id']}/export/pdf")

    payload = {
        "evaluated_at_utc": datetime.now(timezone.utc).isoformat(),
        "reference_postgresql": {
            "period_totals": ref_totals,
            "top_5_states_by_abs_change": ref_states,
        },
        "flagship_investigation": {
            "duration_ms": flag_ms,
            "report": flagship,
            "csv_export_bytes": len(r_csv.content) if r_csv.status_code == 200 else 0,
            "pdf_export_bytes": len(r_pdf.content) if r_pdf.status_code == 200 else 0,
        },
        "scenario_a_simple": {"duration_ms": simple_ms, "status": simple.get("status"), "records": simple.get("records")},
        "scenario_b_ambiguous": {"initial_status": amb.get("status"), "clarified_status": clar_res.get("status")},
        "scenario_c_unsupported": {"status": unsup.get("status"), "direct_answer": unsup.get("direct_answer")},
        "scenario_d_category": {
            "duration_ms": cat_ms,
            "status": cat.get("status"),
            "contribution_analysis": cat.get("contribution_analysis"),
        },
    }
    OUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Flagship status={flagship.get('status')} duration={flag_ms}ms reconciled={flagship.get('contribution_analysis', {}).get('reconciled')}")
    print(f"Simple={simple.get('status')} ({simple_ms}ms) | Ambig={amb.get('status')}->{clar_res.get('status')} | Unsup={unsup.get('status')} | Cat={cat.get('status')} ({cat_ms}ms)")
    print(f"Exports: CSV={payload['flagship_investigation']['csv_export_bytes']}B, PDF={payload['flagship_investigation']['pdf_export_bytes']}B")
    print(f"Saved to {OUT_PATH}")


if __name__ == "__main__":
    main()
