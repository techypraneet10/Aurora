from typing import Any, Dict, List, Optional
from typing_extensions import TypedDict


class AuroraAgentState(TypedDict, total=False):
    """
    Shared state passed between LangGraph nodes in the AURORA agentic workflow.
    Supports complete end-to-end pipeline:
    User Question -> Planner -> SQL Agent -> Analyst -> Insight Generator -> Visualization -> Reporter
    """
    # Primary Phase 6 shared state fields
    user_question: str
    schema_context: str
    generated_sql: str
    query_results: List[Dict[str, Any]]
    columns: List[str]
    row_count: int
    statistical_analysis: Dict[str, Any]
    ai_insights: Dict[str, Any]
    chart_config: Optional[Dict[str, Any]]
    final_response: Dict[str, Any]
    errors: List[str]
    execution_metadata: Dict[str, Any]

    # Backward-compatible fields
    query: str
    session_id: str
    dataset_name: str
    plan: List[str]
    current_step: int
    dataset_context: Dict[str, Any]
    statistical_findings: List[Dict[str, Any]]
    observations: List[str]
    report_markdown: Optional[str]
    traces: List[Dict[str, Any]]
    error: Optional[str]
    gemini_used: bool
