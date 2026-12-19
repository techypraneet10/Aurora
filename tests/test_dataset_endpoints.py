import sys
from pathlib import Path
import pytest
from httpx import ASGITransport, AsyncClient

# Add backend directory to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.main import app


@pytest.mark.asyncio
async def test_dataset_status_endpoint(auth_headers):
    """Verify that /api/v1/dataset/status reports all 9 tables and 1.5M+ records."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get("/api/v1/dataset/status", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ready"
        assert data["total_tables"] == 9
        assert data["total_records"] >= 1500000
        assert data["database_size_mb"] > 50


@pytest.mark.asyncio
async def test_dataset_tables_endpoint(auth_headers):
    """Verify that /api/v1/dataset/tables returns all expected tables."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get("/api/v1/dataset/tables", headers=auth_headers)
        assert response.status_code == 200
        tables = response.json()
        assert len(tables) >= 9
        table_names = [t["table_name"] for t in tables]
        for expected in ["orders", "order_items", "customers", "order_payments", "products", "sellers"]:
            assert expected in table_names


@pytest.mark.asyncio
async def test_dataset_schema_endpoint(auth_headers):
    """Verify that /api/v1/dataset/schema discovers columns, relationships, and revenue semantics."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get("/api/v1/dataset/schema", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert "tables" in data
        assert "relationships" in data
        assert "revenue_semantics" in data

        # Check orders table schema
        assert "orders" in data["tables"]
        order_cols = [c["name"] for c in data["tables"]["orders"]["columns"]]
        assert "order_id" in order_cols
        assert "customer_id" in order_cols
        assert "order_purchase_timestamp" in order_cols

        # Check revenue semantics
        assert "order_payments_revenue" in data["revenue_semantics"]
        assert "order_items_revenue" in data["revenue_semantics"]
        assert "join_warning" in data["revenue_semantics"]


@pytest.mark.asyncio
async def test_dataset_preview_endpoint(auth_headers):
    """Verify that /api/v1/dataset/preview/{table_name} returns real records and columns."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get("/api/v1/dataset/preview/orders?limit=5&offset=0", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["table_name"] == "orders"
        assert data["total_rows"] == 99441
        assert len(data["records"]) == 5
        assert "order_id" in data["records"][0]


@pytest.mark.asyncio
async def test_real_olist_analytics_overview(auth_headers):
    """Verify that /api/v1/analytics/overview returns real Olist KPIs from SQLite."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get("/api/v1/analytics/overview", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["total_orders"] == 99441
        assert data["total_revenue"] > 15000000.0  # R$ 16M+
        assert data["average_order_value"] > 100.0
        assert data["average_delivery_days"] > 10.0
        assert len(data["top_categories"]) > 0
        assert len(data["state_distribution"]) > 0
        assert len(data["payment_distribution"]) > 0
