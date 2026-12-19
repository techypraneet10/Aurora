import sys
from pathlib import Path
import pytest
from httpx import ASGITransport, AsyncClient

# Add backend directory to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.main import app
from app.services.sql_validator import sql_validator
from app.services.sql_executor import sql_executor


def test_sqlglot_validator_accepts_valid_queries():
    """Verify that SQLGlot validator accepts valid SELECT and CTE queries."""
    valid_queries = [
        "SELECT * FROM orders LIMIT 10",
        "SELECT customer_state, COUNT(*) FROM customers GROUP BY customer_state ORDER BY 2 DESC",
        "WITH top_cat AS (SELECT * FROM products) SELECT * FROM top_cat LIMIT 5",
        "SELECT o.order_id, oi.price FROM orders o JOIN order_items oi ON o.order_id = oi.order_id",
    ]
    for q in valid_queries:
        is_valid, err, expr = sql_validator.validate(q)
        assert is_valid is True, f"Expected valid query for '{q}', got error: {err}"
        assert err is None
        assert expr is not None


def test_sqlglot_validator_rejects_forbidden_statements():
    """Verify that SQLGlot validator rejects DDL, DML, multiple statements, and administrative operations."""
    forbidden_cases = [
        ("DROP TABLE orders", "Drop"),
        ("SELECT * FROM orders; DROP TABLE customers;", "Multiple statements"),
        ("DELETE FROM orders WHERE order_id = '123'", "Delete"),
        ("UPDATE orders SET order_status = 'canceled'", "Update"),
        ("INSERT INTO orders (order_id) VALUES ('fake')", "Insert"),
        ("PRAGMA table_info(orders)", "Pragma"),
        ("ATTACH DATABASE 'malicious.db' AS evil", "Dangerous command"),
        ("", "cannot be empty"),
    ]
    for q, expected_keyword in forbidden_cases:
        is_valid, err, _ = sql_validator.validate(q)
        assert is_valid is False, f"Expected rejection for '{q}'"
        assert expected_keyword.lower() in (err or "").lower()


def test_readonly_executor_safety_and_limits():
    """Verify that the read-only SQLite executor properly executes reads and caps row limits."""
    res = sql_executor.execute_query("SELECT order_id, order_status FROM orders LIMIT 15", max_rows=10)
    assert res["status"] == "success"
    assert res["row_count"] == 10
    assert len(res["records"]) == 10
    assert "order_id" in res["columns"]
    assert res["execution_time_ms"] >= 0.0

    # Ensure attempts to execute writes on read-only connection are blocked
    write_res = sql_executor.execute_query("CREATE TABLE test_should_fail (id INT)")
    assert write_res["status"] == "error"
    err_lower = (write_res["error"] or "").lower()
    assert "readonly" in err_lower or "read-only" in err_lower or "attempt to write" in err_lower


@pytest.mark.asyncio
async def test_sql_suggested_questions_endpoint(auth_headers):
    """Verify that /api/v1/sql/suggested-questions returns curated business analytics templates."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get("/api/v1/sql/suggested-questions", headers=auth_headers)
        assert response.status_code == 200
        questions = response.json()
        assert len(questions) >= 5
        q_texts = [q["question"].lower() for q in questions]
        assert any("top 10 product categories" in q for q in q_texts)
        assert any("total number of orders" in q for q in q_texts)
        assert any("percentage of orders were canceled" in q for q in q_texts)
        assert any("review score" in q for q in q_texts)
        assert any("highest sales" in q for q in q_texts)


@pytest.mark.asyncio
async def test_sql_validate_endpoint(auth_headers):
    """Verify that /api/v1/sql/validate catches unsafe and malformed SQL queries."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        # Valid query
        res_valid = await ac.post("/api/v1/sql/validate", json={"sql": "SELECT COUNT(*) FROM orders"}, headers=auth_headers)
        assert res_valid.status_code == 200
        assert res_valid.json()["is_valid"] is True

        # Unsafe query
        res_unsafe = await ac.post("/api/v1/sql/validate", json={"sql": "DROP TABLE order_payments"}, headers=auth_headers)
        assert res_unsafe.status_code == 200
        assert res_unsafe.json()["is_valid"] is False
        assert "drop" in res_unsafe.json()["error"].lower()


@pytest.mark.asyncio
async def test_sql_ask_endpoint_live(auth_headers):
    """Verify live Gemini NL-to-SQL generation and execution via /api/v1/sql/ask."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        payload = {
            "question": "What is the total number of orders?",
            "max_rows": 50,
        }
        response = await ac.post("/api/v1/sql/ask", json=payload, headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert "orders" in data["sql"].lower()
        assert data["row_count"] >= 1
        assert data["execution_time_ms"] > 0
        assert data["generation_time_ms"] > 0
        # Check that the orders count matches 99,441
        first_record = data["records"][0]
        val = list(first_record.values())[0]
        assert val == 99441
