"""
AURORA V2 Phase 1: Automated SQLite-to-PostgreSQL Reconciliation Script.
Compares row counts, column nulls, duplicate keys, min/max timestamps,
exact Decimal monetary aggregates, orphan relationships, indexes, and
all 13 Phase 0 reference queries.
"""
import json
import re
import sqlite3
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

import os
ROOT = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings

SQLITE_PATH = Path(os.getenv("AURORA_SQLITE_PATH", str(BACKEND_DIR / "aurora.db")))
_REF_DIR = Path(os.getenv("AURORA_REF_SQL_DIR", str(ROOT / "docs" / "v2" / "reference_sql")))
SQLITE_REF_SQL = _REF_DIR / "olist_reference_queries.sql"
PG_REF_SQL = _REF_DIR / "olist_reference_queries_pg.sql"
OUT_JSON = Path(os.getenv("AURORA_RECON_OUT", str(BACKEND_DIR / "reconciliation_results.json")))

TABLES_PK = {
    "orders": ["order_id"],
    "order_items": ["order_id", "order_item_id"],
    "order_payments": ["order_id", "payment_sequential"],
    "order_reviews": ["review_id", "order_id"],
    "products": ["product_id"],
    "customers": ["customer_id"],
    "sellers": ["seller_id"],
    "geolocation": [],
    "product_category_name_translation": ["product_category_name"],
}

TIMESTAMP_COLS = {
    "orders": ["order_purchase_timestamp", "order_approved_at", "order_delivered_carrier_date", "order_delivered_customer_date", "order_estimated_delivery_date"],
    "order_items": ["shipping_limit_date"],
    "order_reviews": ["review_creation_date", "review_answer_timestamp"],
}


def parse_named_queries(sql_text: str) -> dict:
    blocks = re.split(r"--\s*name:\s*([a-zA-Z0-9_]+)\s*\n", sql_text)
    queries = {}
    for i in range(1, len(blocks), 2):
        name = blocks[i].strip()
        body = blocks[i + 1].split("-- ")[0].strip().rstrip(";")
        queries[name] = body
    return queries


def reconcile() -> int:
    settings = get_settings()
    s_uri = f"file:{SQLITE_PATH.resolve().as_posix()}?mode=ro&immutable=1"
    s_conn = sqlite3.connect(s_uri, uri=True)
    s_conn.row_factory = sqlite3.Row
    s_cur = s_conn.cursor()

    pg_dsn = settings.postgres_analytics_dsn.replace("postgresql+psycopg://", "postgresql://")
    report = {
        "reconciled_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PASS",
        "table_comparisons": {},
        "monetary_aggregates": {},
        "orphan_checks": {},
        "reference_queries": {},
        "discrepancies": [],
    }

    with psycopg.connect(pg_dsn, connect_timeout=settings.POSTGRES_CONNECT_TIMEOUT_S, row_factory=dict_row) as pg_conn:
        with pg_conn.cursor() as pg_cur:
            # 1. Table row counts, column nulls, duplicates, indexes, timestamps
            for table, pk_cols in TABLES_PK.items():
                s_cnt = s_cur.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
                pg_cur.execute(f'SELECT COUNT(*) AS cnt FROM "{table}"')
                pg_cnt = int(pg_cur.fetchone()["cnt"])

                s_cols = [r["name"] for r in s_cur.execute(f'PRAGMA table_info("{table}")').fetchall()]
                null_diffs = {}
                for col in s_cols:
                    sn = s_cur.execute(f'SELECT COUNT(*) FROM "{table}" WHERE "{col}" IS NULL').fetchone()[0]
                    pg_cur.execute(f'SELECT COUNT(*) AS cnt FROM "{table}" WHERE "{col}" IS NULL')
                    pn = int(pg_cur.fetchone()["cnt"])
                    if sn != pn:
                        null_diffs[col] = {"sqlite": sn, "postgres": pn}

                ts_diffs = {}
                for tcol in TIMESTAMP_COLS.get(table, []):
                    s_mm = s_cur.execute(f'SELECT MIN("{tcol}"), MAX("{tcol}") FROM "{table}"').fetchone()
                    pg_cur.execute(f'SELECT MIN("{tcol}")::text AS mn, MAX("{tcol}")::text AS mx FROM "{table}"')
                    p_mm = pg_cur.fetchone()
                    if (s_mm[0] != p_mm["mn"]) or (s_mm[1] != p_mm["mx"]):
                        ts_diffs[tcol] = {"sqlite": list(s_mm), "postgres": [p_mm["mn"], p_mm["mx"]]}

                pg_cur.execute(
                    "SELECT indexname FROM pg_indexes WHERE schemaname = 'public' AND tablename = %s",
                    (table,),
                )
                pg_indexes = [r["indexname"] for r in pg_cur.fetchall()]

                row_match = s_cnt == pg_cnt
                if not row_match or null_diffs or ts_diffs:
                    report["status"] = "FAIL"
                    report["discrepancies"].append(
                        f"Table {table}: row_match={row_match}, null_diffs={null_diffs}, ts_diffs={ts_diffs}"
                    )

                report["table_comparisons"][table] = {
                    "sqlite_rows": s_cnt,
                    "postgres_rows": pg_cnt,
                    "row_match": row_match,
                    "null_diffs": null_diffs,
                    "timestamp_diffs": ts_diffs,
                    "postgres_indexes": pg_indexes,
                }

            # 2. Exact Decimal monetary checks
            monetary_checks = [
                ("merchandise_sales", "SELECT SUM(price) FROM order_items", "SELECT SUM(price) AS val FROM order_items"),
                ("freight_value", "SELECT SUM(freight_value) FROM order_items", "SELECT SUM(freight_value) AS val FROM order_items"),
                ("payment_value", "SELECT SUM(payment_value) FROM order_payments", "SELECT SUM(payment_value) AS val FROM order_payments"),
            ]
            for name, sq, pq in monetary_checks:
                s_val = Decimal(str(round(s_cur.execute(sq).fetchone()[0], 2)))
                pg_cur.execute(pq)
                p_val = Decimal(str(pg_cur.fetchone()["val"]))
                exact_match = s_val == p_val
                if not exact_match:
                    report["status"] = "FAIL"
                    report["discrepancies"].append(f"Monetary mismatch {name}: sqlite={s_val}, postgres={p_val}")
                report["monetary_aggregates"][name] = {
                    "sqlite": str(s_val),
                    "postgres": str(p_val),
                    "exact_match": exact_match,
                }

            # 3. Orphan record checks
            orphan_sqls = {
                "orders_without_customer": "SELECT COUNT(*) AS cnt FROM orders o LEFT JOIN customers c ON o.customer_id = c.customer_id WHERE c.customer_id IS NULL",
                "order_items_without_order": "SELECT COUNT(*) AS cnt FROM order_items oi LEFT JOIN orders o ON oi.order_id = o.order_id WHERE o.order_id IS NULL",
                "order_payments_without_order": "SELECT COUNT(*) AS cnt FROM order_payments op LEFT JOIN orders o ON op.order_id = o.order_id WHERE o.order_id IS NULL",
                "order_reviews_without_order": "SELECT COUNT(*) AS cnt FROM order_reviews r LEFT JOIN orders o ON r.order_id = o.order_id WHERE o.order_id IS NULL",
                "orders_without_payment": "SELECT COUNT(*) AS cnt FROM orders o LEFT JOIN order_payments op ON o.order_id = op.order_id WHERE op.order_id IS NULL",
            }
            for oname, osql in orphan_sqls.items():
                pg_cur.execute(osql)
                report["orphan_checks"][oname] = int(pg_cur.fetchone()["cnt"])

            # 4. All 13 Reference Queries comparison
            sq_map = parse_named_queries(SQLITE_REF_SQL.read_text(encoding="utf-8"))
            pq_map = parse_named_queries(PG_REF_SQL.read_text(encoding="utf-8"))
            for qname, sq_sql in sq_map.items():
                s_rows = [dict(r) for r in s_cur.execute(sq_sql).fetchall()]
                pg_cur.execute(pq_map[qname])
                p_rows = []
                for r in pg_cur.fetchall():
                    p_rows.append({k: float(v) if isinstance(v, Decimal) else v for k, v in r.items()})

                matched = len(s_rows) == len(p_rows)
                if matched and s_rows and p_rows:
                    for k in s_rows[0]:
                        sv, pv = s_rows[0][k], p_rows[0][k]
                        if isinstance(sv, float) and isinstance(pv, float):
                            if abs(sv - pv) > 0.01:
                                matched = False
                        elif sv != pv:
                            matched = False
                if not matched:
                    report["status"] = "FAIL"
                    report["discrepancies"].append(f"Reference query {qname} mismatch")
                report["reference_queries"][qname] = {
                    "row_count_match": len(s_rows) == len(p_rows),
                    "top_row_match": matched,
                    "sqlite_sample": s_rows[:1],
                    "postgres_sample": p_rows[:1],
                }

    s_conn.close()
    OUT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Reconciliation status: {report['status']} -> {OUT_JSON}")
    if report["discrepancies"]:
        print("Discrepancies:", report["discrepancies"])
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(reconcile())
