import sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.graph.workflow import aurora_workflow


@pytest.mark.asyncio
async def test_aurora_agent_workflow():
    """Verify that the LangGraph multi-agent research workflow executes cleanly."""
    initial_state = {
        "query": "What is the relationship between logistics transit duration and customer review score?",
        "session_id": "test-session-001",
        "dataset_name": "sample_orders.csv",
        "plan": [],
        "current_step": 0,
        "dataset_context": {},
        "statistical_findings": [],
        "observations": [],
        "report_markdown": None,
        "traces": [],
        "error": None,
        "gemini_used": False,
    }

    result = await aurora_workflow.ainvoke(initial_state)

    assert result["current_step"] == 3
    assert len(result["plan"]) > 0
    assert len(result["statistical_findings"]) > 0
    assert result["report_markdown"] is not None
    assert len(result["traces"]) == 3  # planner, analyst, reporter
