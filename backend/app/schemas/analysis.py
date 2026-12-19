from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class InsightRequest(BaseModel):
    """Request payload for natural language query execution and AI insight generation."""
    question: str = Field(
        ...,
        min_length=3,
        max_length=1000,
        description="Natural language business question to analyze",
        json_schema_extra={"example": "Which product categories generate the most revenue?"},
    )
    max_rows: Optional[int] = Field(
        default=500,
        ge=1,
        le=1000,
        description="Maximum result rows to retrieve from SQLite (clamped 1-1000)",
    )


class ChartConfig(BaseModel):
    """Structured configuration for Recharts frontend visualization."""
    chart_type: str = Field(..., description="'bar' | 'line' | 'area' | 'pie' | 'kpi' | 'none'")
    title: str
    x_axis: Optional[str] = None
    y_axis: Optional[str] = None
    labels: List[str] = Field(default_factory=list)
    series: List[Dict[str, Any]] = Field(default_factory=list)
    data: List[Dict[str, Any]] = Field(default_factory=list)
    available_chart_types: List[str] = Field(default_factory=list)
    summary_kpi: Optional[Dict[str, Any]] = None


class ExportReportRequest(BaseModel):
    """Payload to generate downloadable PDF business report or CSV export."""
    question: str
    generated_sql: str
    direct_answer: str
    key_insights: List[str] = Field(default_factory=list)
    business_implications: List[str] = Field(default_factory=list)
    trends_and_patterns: Optional[str] = ""
    anomalies: List[Any] = Field(default_factory=list)
    suggested_questions: List[str] = Field(default_factory=list)
    records: List[Dict[str, Any]] = Field(default_factory=list)
    columns: List[str] = Field(default_factory=list)


class InsightResponse(BaseModel):
    """Complete response payload containing executed SQL, data results, statistical analysis, and AI insights."""
    question: str
    generated_sql: str
    direct_answer: str = Field(..., description="1-2 sentence direct answer with primary numbers")
    key_insights: List[str] = Field(default_factory=list, description="3-5 bullet points grounded in data")
    business_implications: List[str] = Field(default_factory=list, description="Strategic business implications")
    trends_and_patterns: str = Field(default="", description="Observed trajectory, trend direction, or seasonality")
    anomalies: List[Any] = Field(default_factory=list, description="Statistical outliers or unusual spikes")
    suggested_questions: List[str] = Field(default_factory=list, description="3-4 logical follow-up questions")
    statistical_summary: Dict[str, Any] = Field(default_factory=dict, description="Pandas computed statistical metrics")
    chart_config: Optional[Dict[str, Any]] = Field(default=None, description="Inferred Recharts chart configuration")
    records: List[Dict[str, Any]] = Field(default_factory=list, description="Raw query result records")
    columns: List[str] = Field(default_factory=list, description="Output column names")
    row_count: int = Field(default=0, description="Number of rows returned")
    execution_time_ms: float = Field(default=0.0, description="SQLite query execution time in ms")
    generation_time_ms: float = Field(default=0.0, description="Gemini SQL generation time in ms")
    analysis_time_ms: float = Field(default=0.0, description="Pandas analysis and insight synthesis time in ms")
    total_time_ms: float = Field(default=0.0, description="Total pipeline latency in ms")
    status: str = Field(default="success", description="'success' or 'error'")
    error: Optional[str] = None
