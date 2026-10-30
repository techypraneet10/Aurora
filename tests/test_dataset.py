import sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.services.dataset_service import dataset_service


def test_dataset_summary():
    """Verify that the dataset summary generates proper column stats and correlations."""
    summary = dataset_service.get_summary("sample_orders.csv")
    assert summary.total_rows > 0
    assert summary.total_columns > 0
    assert len(summary.columns) > 0
    assert "payment_value" in summary.numeric_summaries
    assert "delivery_days" in summary.numeric_summaries


def test_analytics_overview():
    """Verify high-level BI KPIs calculation."""
    overview = dataset_service.get_analytics_overview("sample_orders.csv")
    assert overview.total_orders > 0
    assert overview.total_revenue > 0
    assert overview.average_order_value > 0
    assert overview.average_delivery_days > 0


def test_cluster_segmentation():
    """Verify that Scikit-Learn KMeans clustering executes without error."""
    clustering = dataset_service.perform_cluster_segmentation("sample_orders.csv", n_clusters=3)
    assert clustering["status"] == "success"
    assert len(clustering["segments"]) == 3
