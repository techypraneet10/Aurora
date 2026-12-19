import sys
from pathlib import Path
import pytest
from httpx import ASGITransport, AsyncClient

# Add backend directory to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.main import app
from app.services.chart_service import chart_service
from app.services.report_export_service import report_export_service


def test_chart_service_kpi_selection():
    """Verify that a single scalar metric automatically configures a KPI card."""
    records = [{"total_orders": 99441}]
    columns = ["total_orders"]
    cfg = chart_service.generate_chart_config(records, columns, "Total Orders")

    assert cfg["chart_type"] == "kpi"
    assert cfg["summary_kpi"] is not None
    assert cfg["summary_kpi"]["value"] == 99441.0
    assert "kpi" in cfg["available_chart_types"]


def test_chart_service_time_series_selection():
    """Verify that temporal data columns select a Line/Area trend chart."""
    records = [
        {"order_month": "2017-01", "order_count": 800},
        {"order_month": "2017-02", "order_count": 1600},
        {"order_month": "2017-03", "order_count": 2500},
    ]
    columns = ["order_month", "order_count"]
    cfg = chart_service.generate_chart_config(records, columns, "Monthly Trends")

    assert cfg["chart_type"] == "line"
    assert cfg["x_axis"] == "order_month"
    assert cfg["y_axis"] == "order_count"
    assert "line" in cfg["available_chart_types"]
    assert "area" in cfg["available_chart_types"]


def test_chart_service_categorical_selection():
    """Verify that category comparisons configure a Bar/Pie chart."""
    records = [
        {"product_category": "health_beauty", "revenue": 1258681.34},
        {"product_category": "watches_gifts", "revenue": 1205005.68},
        {"product_category": "bed_bath_table", "revenue": 1036988.68},
    ]
    columns = ["product_category", "revenue"]
    cfg = chart_service.generate_chart_config(records, columns, "Top Categories")

    assert cfg["chart_type"] == "bar"
    assert cfg["x_axis"] == "product_category"
    assert cfg["y_axis"] == "revenue"
    assert "bar" in cfg["available_chart_types"]
    assert "pie" in cfg["available_chart_types"]


def test_csv_export_service():
    """Verify standard RFC-4180 CSV byte generation."""
    records = [
        {"state": "SP", "sales": 5202955.05},
        {"state": "RJ", "sales": 1824092.67},
    ]
    columns = ["state", "sales"]
    csv_bytes = report_export_service.generate_csv(records, columns)

    assert len(csv_bytes) > 20
    text = csv_bytes.decode("utf-8")
    assert "state,sales" in text
    assert "SP,5202955.05" in text


def test_pdf_report_service():
    """Verify ReportLab PDF generation with executive styling."""
    report_data = {
        "question": "Which states generate the highest sales?",
        "generated_sql": "SELECT customer_state, SUM(price) FROM customers JOIN orders JOIN order_items GROUP BY 1",
        "direct_answer": "São Paulo (SP) generates the highest sales volume at R$ 5,202,955.05.",
        "key_insights": [
            "São Paulo commands 38.28% of overall marketplace revenue.",
            "Top 3 states account for 63.36% of all sales.",
        ],
        "business_implications": [
            "Establish regional warehousing near SP fulfillment centers.",
        ],
        "records": [
            {"state": "SP", "sales": 5202955.05},
            {"state": "RJ", "sales": 1824092.67},
        ],
        "columns": ["state", "sales"],
    }
    pdf_bytes = report_export_service.generate_pdf_report(report_data)

    assert len(pdf_bytes) > 1000
    assert pdf_bytes.startswith(b"%PDF")


@pytest.mark.asyncio
async def test_export_csv_and_pdf_endpoints(auth_headers):
    """Verify HTTP endpoints for downloading CSV and PDF reports."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        payload = {
            "question": "What is the total number of orders?",
            "generated_sql": "SELECT COUNT(*) FROM orders",
            "direct_answer": "There are 99,441 lifetime orders on Olist.",
            "key_insights": ["The total order count is 99,441."],
            "business_implications": ["Maintain platform scaling."],
            "records": [{"total_orders": 99441}],
            "columns": ["total_orders"],
        }

        # CSV endpoint
        csv_resp = await ac.post("/api/v1/analysis/export/csv", json=payload, headers=auth_headers)
        assert csv_resp.status_code == 200
        assert "text/csv" in csv_resp.headers.get("content-type", "")
        assert "attachment" in csv_resp.headers.get("content-disposition", "")
        assert len(csv_resp.content) > 10

        # PDF endpoint
        pdf_resp = await ac.post("/api/v1/analysis/export/pdf", json=payload, headers=auth_headers)
        assert pdf_resp.status_code == 200
        assert "application/pdf" in pdf_resp.headers.get("content-type", "")
        assert "attachment" in pdf_resp.headers.get("content-disposition", "")
        assert pdf_resp.content.startswith(b"%PDF")

