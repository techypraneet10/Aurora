from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ColumnSummary(BaseModel):
    name: str
    dtype: str
    non_null_count: int
    unique_count: int
    sample_values: List[Any]


class NumericSummary(BaseModel):
    mean: float
    std: float
    min: float
    q25: float
    median: float
    q75: float
    max: float


class DatasetSummaryResponse(BaseModel):
    dataset_name: str
    total_rows: int
    total_columns: int
    columns: List[ColumnSummary]
    numeric_summaries: Dict[str, NumericSummary]
    category_counts: Dict[str, Dict[str, int]]
    correlations: Dict[str, Dict[str, float]]
    sample_records: List[Dict[str, Any]]


class OrderRecord(BaseModel):
    order_id: str
    customer_id: str
    order_status: str
    order_purchase_timestamp: str
    payment_type: str
    payment_value: float
    freight_value: float
    customer_city: str
    customer_state: str
    product_category_name: str
    review_score: int
    delivery_days: float


class AnalyticsOverview(BaseModel):
    total_orders: int
    total_revenue: float
    average_order_value: float
    average_delivery_days: float
    average_review_score: float
    top_categories: List[Dict[str, Any]]
    state_distribution: List[Dict[str, Any]]
    payment_distribution: List[Dict[str, Any]]
