from decimal import Decimal
import psycopg
import pytest

from app.config import get_settings
from app.services.schema_service import schema_discovery_service
from app.services.sql_agent import sql_agent
from app.services.sql_executor import sql_executor


def _pg_available() -> bool:
    settings = get_settings()
    dsn = settings.postgres_analytics_dsn.replace("postgresql+psycopg://", "postgresql://")
    try:
        with psycopg.connect(dsn, connect_timeout=2) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
        return True
    except Exception:
        return False


PG_READY = _pg_available()
pytestmark = pytest.mark.skipif(not PG_READY, reason="PostgreSQL container is not reachable")


def test_postgresql_connectivity_and_row_counts():
    tables = schema_discovery_service.discover_tables(dialect="postgresql")
    counts = {t["table_name"]: t["row_count"] for t in tables}
    assert counts["orders"] == 99441
    assert counts["order_items"] == 112650
    assert counts["customers"] == 99441
    assert counts["order_payments"] == 103886
    assert counts["order_reviews"] == 99224
    assert counts["products"] == 32951
    assert counts["sellers"] == 3095
    assert counts["geolocation"] == 1000163
    assert counts["product_category_name_translation"] == 71


def test_postgresql_monetary_precision_and_sept_2016():
    res = sql_executor.execute_query(
        """
        WITH items_per_order AS (SELECT order_id, SUM(price) AS p, SUM(freight_value) AS f FROM order_items GROUP BY order_id),
        payments_per_order AS (SELECT order_id, SUM(payment_value) AS v FROM order_payments GROUP BY order_id)
        SELECT
            ROUND(SUM(i.p)::numeric, 2) AS merch,
            ROUND(SUM(i.f)::numeric, 2) AS freight,
            ROUND(SUM(p.v)::numeric, 2) AS paid
        FROM orders o
        LEFT JOIN items_per_order i ON o.order_id = i.order_id
        LEFT JOIN payments_per_order p ON o.order_id = p.order_id
        """,
        dialect="postgresql",
    )
    assert res["status"] == "success"
    row = res["records"][0]
    assert Decimal(str(row["merch"])) == Decimal("13591643.70")
    assert Decimal(str(row["freight"])) == Decimal("2251909.54")
    assert Decimal(str(row["paid"])) == Decimal("16008872.12")

    sept = sql_executor.execute_query(
        """
        WITH payments_per_order AS (SELECT order_id, SUM(payment_value) AS pv FROM order_payments GROUP BY order_id)
        SELECT COUNT(DISTINCT o.order_id) AS cnt
        FROM orders o
        LEFT JOIN payments_per_order p ON o.order_id = p.order_id
        WHERE TO_CHAR(DATE_TRUNC('month', o.order_purchase_timestamp), 'YYYY-MM') = '2016-09'
        """,
        dialect="postgresql",
    )
    assert sept["records"][0]["cnt"] == 4


def test_postgresql_readonly_role_blocks_writes():
    res = sql_executor.execute_query("DELETE FROM orders WHERE order_id = 'nonexistent'", dialect="postgresql")
    assert res["status"] == "error"
    assert res["error_category"] == "permission_error"


@pytest.mark.asyncio
async def test_postgresql_live_nl2sql_query():
    res = await sql_agent.ask("Which are the top 5 product categories by total merchandise revenue?", dialect="postgresql")
    assert res["status"] == "success"
    assert res["dialect"] == "postgresql"
    assert res["row_count"] >= 5
    assert res["records"][0]["product_category"] == "health_beauty"
