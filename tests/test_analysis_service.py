import sys
from pathlib import Path
import pytest
from httpx import ASGITransport, AsyncClient

# Add backend directory to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.main import app
from app.services.pandas_analysis_service import pandas_analysis_service


def test_pandas_analysis_service_numeric_summaries():
    """Verify that PandasAnalysisService accurately computes descriptive statistics."""
    sample_records = [
        {"item": "A", "price": 100.0, "quantity": 2},
        {"item": "B", "price": 200.0, "quantity": 4},
        {"item": "C", "price": 300.0, "quantity": 6},
        {"item": "D", "price": 400.0, "quantity": 8},
        {"item": "E", "price": 500.0, "quantity": 10},
    ]
    columns = ["item", "price", "quantity"]

    res = pandas_analysis_service.analyze_query_results(sample_records, columns)
    assert res["status"] == "success"
    assert res["row_count"] == 5

    price_stats = res["numeric_summaries"]["price"]
    assert price_stats["sum"] == 1500.0
    assert price_stats["mean"] == 300.0
    assert price_stats["median"] == 300.0
    assert price_stats["min"] == 100.0
    assert price_stats["max"] == 500.0
    assert price_stats["q25"] == 200.0
    assert price_stats["q75"] == 400.0
    assert price_stats["iqr"] == 200.0


def test_pandas_analysis_service_group_concentration():
    """Verify Pareto concentration and share calculations across categories."""
    sample_records = [
        {"category": "health_beauty", "revenue": 1000.0},
        {"category": "watches_gifts", "revenue": 500.0},
        {"category": "bed_bath_table", "revenue": 300.0},
        {"category": "sports_leisure", "revenue": 200.0},
    ]
    columns = ["category", "revenue"]

    res = pandas_analysis_service.analyze_query_results(sample_records, columns)
    group_comp = res["group_comparisons"]
    assert group_comp is not None
    assert group_comp["total_sum"] == 2000.0

    top = group_comp["top_contributor"]
    assert top["category"] == "health_beauty"
    assert top["value"] == 1000.0
    assert top["share_pct"] == 50.0

    # Top 3 share: (1000 + 500 + 300) / 2000 = 90%
    assert group_comp["top_3_share_pct"] == 90.0
    assert group_comp["top_to_second_ratio"] == 2.0


def test_pandas_analysis_service_trend_analysis():
    """Verify period-over-period differences, pct_change and growth classification."""
    sample_records = [
        {"month": "2017-01", "orders": 100},
        {"month": "2017-02", "orders": 150},
        {"month": "2017-03", "orders": 200},
        {"month": "2017-04", "orders": 400},
    ]
    columns = ["month", "orders"]

    res = pandas_analysis_service.analyze_query_results(sample_records, columns)
    trend = res["trend_analysis"]
    assert trend is not None
    assert trend["has_trend"] is True
    assert trend["peak_period"] == "2017-04"
    assert trend["peak_value"] == 400.0
    assert trend["trough_period"] == "2017-01"
    assert trend["overall_growth_pct"] == 300.0
    assert trend["trend_direction"] == "strong_growth"


def test_pandas_analysis_service_anomaly_detection():
    """Verify IQR outlier detection for extreme spikes."""
    sample_records = [
        {"seller": "s1", "sales": 100.0},
        {"seller": "s2", "sales": 110.0},
        {"seller": "s3", "sales": 105.0},
        {"seller": "s4", "sales": 115.0},
        {"seller": "s5", "sales": 95.0},
        {"seller": "s6", "sales": 102.0},
        {"seller": "s_outlier", "sales": 2500.0},  # Massive outlier
    ]
    columns = ["seller", "sales"]

    res = pandas_analysis_service.analyze_query_results(sample_records, columns)
    anomalies = res["anomalies"]
    assert len(anomalies) >= 1
    outlier = anomalies[0]
    assert outlier["type"] == "high_outlier"
    assert outlier["value"] == 2500.0
    assert "s_outlier" in outlier["label"]


@pytest.mark.asyncio
async def test_analysis_insights_api_endpoint(auth_headers):
    """Verify POST /api/v1/analysis/insights executes SQL, computes Pandas stats, and synthesizes Gemini insights."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        payload = {
            "question": "Which product categories generate the most revenue?",
            "max_rows": 10,
        }
        response = await ac.post("/api/v1/analysis/insights", json=payload, headers=auth_headers)
        assert response.status_code == 200
        data = response.json()

        assert data["status"] == "success"
        assert len(data["generated_sql"]) > 10
        assert len(data["direct_answer"]) > 10
        assert len(data["key_insights"]) >= 3
        assert len(data["business_implications"]) >= 1
        assert len(data["records"]) > 0
        assert data["row_count"] > 0
        assert "statistical_summary" in data
        assert data["total_time_ms"] > 0

