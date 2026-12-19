import sqlite3
from decimal import Decimal
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.semantic.catalog_service import semantic_catalog_service
from app.services.sql_executor import sql_executor
from app.services.sql_validator import sql_validator

DB_PATH = Path(__file__).resolve().parent.parent / "backend" / "aurora.db"


def test_semantic_catalog_structure_and_version():
    catalog = semantic_catalog_service.get_catalog()
    assert catalog.catalog_version == "2.0.0"
    assert catalog.dataset.record_count == 1550922
    assert len(catalog.tables) == 9
    assert len(catalog.metrics) >= 12
    assert len(catalog.glossary) >= 8


def test_metric_resolution_and_ambiguous_terms():
    rev = semantic_catalog_service.resolve_metric("revenue")
    assert rev["metric"]["metric_id"] == "merchandise_revenue"
    assert "Gross Payment Volume" in rev["distinction_note"]
    assert "profit" in rev["ambiguous_terms"]

    gmv = semantic_catalog_service.resolve_metric("gmv")
    assert gmv["metric"]["metric_id"] == "gross_payment_volume"
    assert rev["metric"]["metric_id"] != gmv["metric"]["metric_id"]


def test_cardinality_aware_sql_validator_blocks_unsafe_joins():
    unsafe_sql = """
    SELECT o.order_id, SUM(oi.price) AS merch, SUM(op.payment_value) AS paid
    FROM orders o
    JOIN order_items oi ON o.order_id = oi.order_id
    JOIN order_payments op ON o.order_id = op.order_id
    GROUP BY o.order_id
    """
    ok, err, _ = sql_validator.validate(unsafe_sql, dialect="postgresql")
    assert ok is False
    assert "Cartesian" in (err or "")

    unsafe_geo = "SELECT o.order_id, g.geolocation_city FROM orders o JOIN customers c ON o.customer_id = c.customer_id JOIN geolocation g ON c.customer_zip_code_prefix = g.geolocation_zip_code_prefix"
    ok_geo, err_geo, _ = sql_validator.validate(unsafe_geo, dialect="postgresql")
    assert ok_geo is False
    assert "geolocation" in (err_geo or "").lower()


def test_cardinality_aware_sql_validator_allows_cte_preaggregation():
    safe_sql = """
    WITH items_per_order AS (
        SELECT order_id, SUM(price) AS merchandise_sales FROM order_items GROUP BY order_id
    ),
    payments_per_order AS (
        SELECT order_id, SUM(payment_value) AS payment_value FROM order_payments GROUP BY order_id
    )
    SELECT
        TO_CHAR(DATE_TRUNC('month', o.order_purchase_timestamp), 'YYYY-MM') AS order_month,
        ROUND(COALESCE(SUM(i.merchandise_sales), 0)::numeric, 2) AS merchandise_sales,
        ROUND(COALESCE(SUM(p.payment_value), 0)::numeric, 2) AS payment_value
    FROM orders o
    LEFT JOIN items_per_order i ON o.order_id = i.order_id
    LEFT JOIN payments_per_order p ON o.order_id = p.order_id
    GROUP BY order_month
    ORDER BY order_month
    """
    ok, err, _ = sql_validator.validate(safe_sql, dialect="postgresql")
    assert ok is True, f"Unexpected validation error: {err}"


def test_revenue_and_payment_inflation_regression_sqlite(tmp_path):
    if DB_PATH.exists():
        uri = f"file:{DB_PATH.resolve().as_posix()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True)
        cur = conn.cursor()

        naive = cur.execute(
            """
            SELECT COUNT(*), ROUND(SUM(oi.price), 2), ROUND(SUM(op.payment_value), 2)
            FROM orders o
            JOIN order_items oi ON o.order_id = oi.order_id
            JOIN order_payments op ON o.order_id = op.order_id
            """
        ).fetchone()
        assert naive[0] == 117601
        assert Decimal(str(naive[1])) - Decimal("13591643.70") == Decimal("617471.64")
        assert Decimal(str(naive[2])) - Decimal("16008872.12") == Decimal("4299262.59")

        safe = cur.execute(
            """
            WITH items_per_order AS (SELECT order_id, SUM(price) AS p FROM order_items GROUP BY order_id),
            payments_per_order AS (SELECT order_id, SUM(payment_value) AS v FROM order_payments GROUP BY order_id)
            SELECT ROUND(SUM(i.p), 2), ROUND(SUM(p.v), 2)
            FROM orders o
            LEFT JOIN items_per_order i ON o.order_id = i.order_id
            LEFT JOIN payments_per_order p ON o.order_id = p.order_id
            """
        ).fetchone()
        conn.close()
        assert Decimal(str(safe[0])) == Decimal("13591643.70")
        assert Decimal(str(safe[1])) == Decimal("16008872.12")
        return

    # Isolated CI synthetic SQLite fixture when full aurora.db is not present
    db_file = tmp_path / "ci_inflation.db"
    conn = sqlite3.connect(db_file)
    conn.executescript(
        """
        CREATE TABLE orders (order_id TEXT PRIMARY KEY);
        CREATE TABLE order_items (order_id TEXT, price REAL);
        CREATE TABLE order_payments (order_id TEXT, payment_value REAL);
        INSERT INTO orders VALUES ('o1');
        INSERT INTO order_items VALUES ('o1', 100.0), ('o1', 50.0);
        INSERT INTO order_payments VALUES ('o1', 75.0), ('o1', 75.0);
        """
    )
    naive = conn.execute(
        "SELECT COUNT(*), SUM(oi.price), SUM(op.payment_value) FROM orders o JOIN order_items oi ON o.order_id = oi.order_id JOIN order_payments op ON o.order_id = op.order_id"
    ).fetchone()
    safe = conn.execute(
        """
        WITH items_per_order AS (SELECT order_id, SUM(price) AS p FROM order_items GROUP BY order_id),
        payments_per_order AS (SELECT order_id, SUM(payment_value) AS v FROM order_payments GROUP BY order_id)
        SELECT SUM(i.p), SUM(p.v)
        FROM orders o
        LEFT JOIN items_per_order i ON o.order_id = i.order_id
        LEFT JOIN payments_per_order p ON o.order_id = p.order_id
        """
    ).fetchone()
    conn.close()
    assert naive == (4, 300.0, 300.0)
    assert safe == (150.0, 150.0)


def test_september_2016_inner_vs_left_join_regression(tmp_path):
    if DB_PATH.exists():
        inner_res = sql_executor.execute_query(
            """
            SELECT COUNT(DISTINCT o.order_id) AS cnt
            FROM orders o
            JOIN order_payments p ON o.order_id = p.order_id
            WHERE strftime('%Y-%m', o.order_purchase_timestamp) = '2016-09'
            """,
            dialect="sqlite",
        )
        left_res = sql_executor.execute_query(
            """
            WITH payments_per_order AS (SELECT order_id, SUM(payment_value) AS pv FROM order_payments GROUP BY order_id)
            SELECT COUNT(DISTINCT o.order_id) AS cnt
            FROM orders o
            LEFT JOIN payments_per_order p ON o.order_id = p.order_id
            WHERE strftime('%Y-%m', o.order_purchase_timestamp) = '2016-09'
            """,
            dialect="sqlite",
        )
        assert inner_res["records"][0]["cnt"] == 3
        assert left_res["records"][0]["cnt"] == 4
        return

    db_file = tmp_path / "ci_sep2016.db"
    conn = sqlite3.connect(db_file)
    conn.executescript(
        """
        CREATE TABLE orders (order_id TEXT PRIMARY KEY, order_purchase_timestamp TEXT);
        CREATE TABLE order_payments (order_id TEXT, payment_value REAL);
        INSERT INTO orders VALUES
            ('s1', '2016-09-01 10:00:00'),
            ('s2', '2016-09-02 10:00:00'),
            ('s3', '2016-09-03 10:00:00'),
            ('s4', '2016-09-04 10:00:00');
        INSERT INTO order_payments VALUES ('s1', 10.0), ('s2', 20.0), ('s3', 30.0);
        """
    )
    inner_cnt = conn.execute(
        "SELECT COUNT(DISTINCT o.order_id) FROM orders o JOIN order_payments p ON o.order_id = p.order_id WHERE strftime('%Y-%m', o.order_purchase_timestamp) = '2016-09'"
    ).fetchone()[0]
    left_cnt = conn.execute(
        "WITH payments_per_order AS (SELECT order_id, SUM(payment_value) AS pv FROM order_payments GROUP BY order_id) SELECT COUNT(DISTINCT o.order_id) FROM orders o LEFT JOIN payments_per_order p ON o.order_id = p.order_id WHERE strftime('%Y-%m', o.order_purchase_timestamp) = '2016-09'"
    ).fetchone()[0]
    conn.close()
    assert inner_cnt == 3
    assert left_cnt == 4


@pytest.mark.asyncio
async def test_metadata_and_catalog_api_endpoints(auth_headers):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r_cat = await client.get("/api/v1/dataset/catalog", headers=auth_headers)
        assert r_cat.status_code == 200
        body = r_cat.json()
        assert body["catalog_version"] == "2.0.0"
        assert len(body["metrics"]) >= 12

        r_search = await client.get("/api/v1/dataset/catalog/metrics?q=freight", headers=auth_headers)
        assert r_search.status_code == 200
        assert r_search.json()["count"] >= 1

        r_res = await client.get("/api/v1/dataset/catalog/resolve?term=gmv", headers=auth_headers)
        assert r_res.status_code == 200
        assert r_res.json()["metric"]["metric_id"] == "gross_payment_volume"

        r_drift = await client.get("/api/v1/dataset/drift", headers=auth_headers)
        assert r_drift.status_code == 200
        assert "drift_detected" in r_drift.json()
