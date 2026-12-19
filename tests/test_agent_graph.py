import sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.graph.workflow import aurora_workflow


@pytest.mark.asyncio
async def test_aurora_agent_workflow_full_pipeline():
    """
    Verify that the complete 6-agent LangGraph workflow executes end-to-end:
    Planner -> SQL Agent -> Analyst -> Insight Generator -> Visualization -> Reporter
    """
    initial_state = {
        "user_question": "What is the relationship between logistics transit duration and customer review score?",
        "query": "What is the relationship between logistics transit duration and customer review score?",
        "session_id": "test-session-phase6",
        "traces": [],
        "errors": [],
    }

    result = await aurora_workflow.ainvoke(initial_state)

    # 1. State integrity
    assert result["current_step"] == 6
    assert len(result["plan"]) > 0
    assert len(result["traces"]) == 6

    # 2. Trace roles in sequential order
    roles = [t["agent_role"] for t in result["traces"]]
    assert roles == [
        "planner",
        "sql_agent",
        "analyst",
        "insight_generator",
        "visualization",
        "reporter",
    ]

    # 3. Final response schema verification
    final_resp = result.get("final_response")
    assert final_resp is not None
    assert final_resp["status"] in ["success", "error"]
    assert "direct_answer" in final_resp
    assert isinstance(final_resp["key_insights"], list)
    assert isinstance(final_resp["suggested_questions"], list)
    assert result.get("report_markdown") is not None
    assert "# AURORA Executive Business Intelligence Report" in result["report_markdown"]


@pytest.mark.asyncio
async def test_aurora_workflow_benchmark_top_categories():
    """Benchmark Question 1: Top 10 product categories by revenue."""
    initial_state = {
        "user_question": "What are the top 10 product categories by revenue?",
        "max_rows": 50,
        "traces": [],
        "errors": [],
    }
    result = await aurora_workflow.ainvoke(initial_state)
    final = result.get("final_response", {})

    assert final["status"] == "success"
    assert len(final["records"]) > 0
    assert len(final["key_insights"]) > 0
    assert final["chart_config"] is not None
    # Category ranking should select a bar chart
    assert final["chart_config"]["chart_type"] in ["bar", "pie"]


@pytest.mark.asyncio
async def test_aurora_workflow_benchmark_monthly_trends():
    """Benchmark Question 2: Monthly order trends."""
    initial_state = {
        "user_question": "What are the monthly order trends over time?",
        "max_rows": 50,
        "traces": [],
        "errors": [],
    }
    result = await aurora_workflow.ainvoke(initial_state)
    final = result.get("final_response", {})

    assert final["status"] == "success"
    assert len(final["records"]) > 0
    # Monthly trend should select line or area chart
    if final["chart_config"]:
        assert final["chart_config"]["chart_type"] in ["line", "area", "bar"]


@pytest.mark.asyncio
async def test_aurora_workflow_benchmark_sales_by_state():
    """Benchmark Question 3: Sales by state."""
    initial_state = {
        "user_question": "Which customer states generate the highest sales?",
        "max_rows": 50,
        "traces": [],
        "errors": [],
    }
    result = await aurora_workflow.ainvoke(initial_state)
    final = result.get("final_response", {})

    assert final["status"] == "success"
    assert len(final["records"]) > 0
    assert "SP" in str(final["records"]) or "RJ" in str(final["records"])


@pytest.mark.asyncio
async def test_aurora_workflow_benchmark_reviews_by_category():
    """Benchmark Question 4: Average review score by category."""
    initial_state = {
        "user_question": "What is the average review score by product category?",
        "max_rows": 50,
        "traces": [],
        "errors": [],
    }
    result = await aurora_workflow.ainvoke(initial_state)
    final = result.get("final_response", {})

    assert final["status"] == "success"
    assert len(final["records"]) > 0


@pytest.mark.asyncio
async def test_aurora_workflow_benchmark_unusual_patterns():
    """Benchmark Question 5: Unusual order-value patterns."""
    initial_state = {
        "user_question": "What are the highest value orders or unusual order-value patterns?",
        "max_rows": 50,
        "traces": [],
        "errors": [],
    }
    result = await aurora_workflow.ainvoke(initial_state)
    final = result.get("final_response", {})

    assert final["status"] == "success"
    assert len(final["records"]) > 0
    assert "statistical_summary" in final


@pytest.mark.asyncio
async def test_aurora_workflow_empty_results_graceful_handling(monkeypatch):
    """Verify with a controlled provider fixture that 0 matching records produces an informative response without error."""
    from app.services.gemini_client import gemini_service

    async def _mock_gen(prompt: str, **kwargs):
        if "SELECT" in prompt or "PostgreSQL" in prompt or "SQL" in prompt:
            return "SELECT order_id, order_status FROM orders WHERE customer_id = 'nonexistent_customer_id_9999999' LIMIT 50"
        return '{"direct_answer": "0 matching records were found for that customer_id.", "key_insights": []}'

    monkeypatch.setattr(gemini_service, "generate_text", _mock_gen)
    initial_state = {
        "user_question": "Show all orders where customer_id = 'nonexistent_customer_id_9999999'",
        "max_rows": 50,
        "traces": [],
        "errors": [],
    }
    result = await aurora_workflow.ainvoke(initial_state)
    final = result.get("final_response", {})

    assert final["status"] == "success"
    assert final["row_count"] == 0
    assert "0" in final["direct_answer"] or "no records" in final["direct_answer"].lower()
    assert result["current_step"] == 6


@pytest.mark.asyncio
async def test_aurora_workflow_simulated_quota_exhaustion(monkeypatch):
    """Verify that provider quota exhaustion remains distinct from empty results and unsupported questions."""
    from app.services.gemini_client import gemini_service

    async def _mock_quota_err(*args, **kwargs):
        raise RuntimeError("ClientError: 429 RESOURCE_EXHAUSTED: GenerateRequestsPerDayPerProjectPerModel-FreeTier exceeded")

    monkeypatch.setattr(gemini_service, "generate_text", _mock_quota_err)
    initial_state = {
        "user_question": "List distinct seller zip codes with more than 1000 shipments in 2018",
        "max_rows": 50,
        "traces": [],
        "errors": [],
    }
    result = await aurora_workflow.ainvoke(initial_state)
    final = result.get("final_response", {})
    assert final["status"] == "error"


@pytest.mark.asyncio
async def test_aurora_workflow_unsupported_question_distinct():
    """Verify unsupported questions return denied/unsupported rather than empty results or provider error."""
    from app.investigation.workflow_v2 import run_investigation_v2

    rep = await run_investigation_v2("What is our EBITDA margin?", dialect="postgresql")
    assert rep["status"] == "denied"
    assert rep["intent"]["intent_type"] == "unsupported_request"


@pytest.mark.asyncio
async def test_aurora_workflow_invalid_sql_recovery():
    """Verify that an uncorrectable SQL error is handled in a controlled manner without crashing."""
    initial_state = {
        "user_question": "SELECT nonexistent_column_xyz FROM nonexistent_table_12345",
        "max_rows": 50,
        "traces": [],
        "errors": [],
    }
    result = await aurora_workflow.ainvoke(initial_state)
    final = result.get("final_response", {})

    assert result["current_step"] == 6
    assert len(result["traces"]) == 6
    # Should report controlled status
    assert final["status"] in ["error", "success"]
