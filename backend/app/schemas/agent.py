from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from app.schemas.analysis import ChartConfig


class AgentRunRequest(BaseModel):
    query: str = Field(..., min_length=3, description="Business intelligence query or research question")
    dataset_name: str = Field(default="sample_orders.csv", description="Dataset to analyze from olist directory")
    focus_metric: Optional[str] = Field(default=None, description="Optional metric focus (e.g., revenue, delivery_days, review_score)")
    max_rows: Optional[int] = Field(default=500, description="Maximum number of database rows to retrieve")


class TraceStep(BaseModel):
    step_number: int
    agent_role: str
    thought_process: Optional[str] = None
    action_taken: Optional[str] = None
    observation_data: Optional[str] = None
    execution_time_ms: Optional[float] = None


class AgentRunResponse(BaseModel):
    session_id: str
    status: str
    query: str
    dataset_name: str
    plan: List[str] = Field(default_factory=list)
    findings: List[Dict[str, Any]] = Field(default_factory=list)
    report_markdown: Optional[str] = None
    traces: List[TraceStep] = Field(default_factory=list)
    total_execution_time_ms: float = 0.0
    gemini_used: bool = False
    error: Optional[str] = None

    # End-to-end analytical insight & visualization payload from LangGraph workflow
    question: Optional[str] = None
    generated_sql: Optional[str] = None
    direct_answer: Optional[str] = None
    key_insights: List[str] = Field(default_factory=list)
    business_implications: List[str] = Field(default_factory=list)
    trends_and_patterns: Optional[str] = None
    anomalies: List[Any] = Field(default_factory=list)
    suggested_questions: List[str] = Field(default_factory=list)
    statistical_summary: Dict[str, Any] = Field(default_factory=dict)
    chart_config: Optional[ChartConfig] = None
    records: List[Dict[str, Any]] = Field(default_factory=list)
    columns: List[str] = Field(default_factory=list)
    row_count: int = 0
    execution_time_ms: float = 0.0
    generation_time_ms: float = 0.0
    analysis_time_ms: float = 0.0
    total_time_ms: float = 0.0
