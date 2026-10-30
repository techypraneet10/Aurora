from typing import Any, Dict, List, Optional
from typing_extensions import TypedDict


class AuroraAgentState(TypedDict):
    """
    Shared state passed between LangGraph nodes in the AURORA research workflow.
    """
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
