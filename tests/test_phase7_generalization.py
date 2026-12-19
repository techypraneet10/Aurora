"""
Phase 7 — Semantic Generalization, Multi-Step Planning, Numerical Verification & Reliability Tests.
"""
import pytest
from app.investigation.intent_classifier import build_semantic_intent_contract, classify_intent
from app.investigation.models import SchemaDiscoveryResult
from app.investigation.planner import build_investigation_plan
from app.investigation.workflow_v2 import run_investigation_v2
from app.semantic.deterministic_compiler import compile_deterministic_sql
from app.services.gemini_client import classify_gemini_error
from app.services.sql_agent import sql_agent
from app.services.sql_validator import SQLValidator


@pytest.mark.asyncio
async def test_phase7_temporal_and_category_generalization():
    # QN YYYY format ("Q4 2017")
    res_q4 = await sql_agent.ask("How many orders were placed in Q4 2017?", dialect="postgresql")
    assert res_q4["status"] == "success"
    assert res_q4["sql_source"] == "deterministic_compiled"
    assert res_q4["gemini_calls"] == 0
    assert int(res_q4["records"][0]["total_orders"]) == 17848

    # Month YYYY format ("December 2017")
    res_dec = await sql_agent.ask("How many orders were purchased in December 2017?", dialect="postgresql")
    assert res_dec["status"] == "success"
    assert res_dec["sql_source"] == "deterministic_compiled"
    assert int(res_dec["records"][0]["total_orders"]) == 5673

    # Single-word Olist catalog categories (housewares, telephony, auto)
    for cat, exp_rev, exp_cnt in [
        ("housewares", 111041.31, 1002),
        ("telephony", 54790.09, 1009),
    ]:
        q = f"What is the total merchandise revenue and order count for {cat} in 2018-Q1?"
        res = await sql_agent.ask(q, dialect="postgresql")
        assert res["status"] == "success"
        assert res["sql_source"] == "deterministic_compiled"
        assert float(res["records"][0]["total_merchandise_revenue"]) == exp_rev
        assert int(res["records"][0]["total_order_count"]) == exp_cnt

    res_auto = await sql_agent.ask(
        "What is the total merchandise revenue and order count for auto in 2018-Q2?",
        dialect="postgresql",
    )
    assert res_auto["status"] == "success"
    assert float(res_auto["records"][0]["total_merchandise_revenue"]) == 135964.82
    assert int(res_auto["records"][0]["total_order_count"]) == 906

    # Unrecognized snake_case category must NOT silently compile without filter
    assert compile_deterministic_sql("What is the total merchandise revenue for nonexistent_xyz_cat in 2018-Q1?") is None


def test_phase7_unsupported_metrics_and_explicit_status_contract():
    for q in ["What is our EBITDA margin?", "What is our operating margin?", "What is our ROI?", "What is customer LTV?"]:
        intent = classify_intent(q)
        assert intent.intent_type == "unsupported_request"

    # Explicit order_status = 'shipped' must be allowed by SemanticIntentContract
    c_ship = build_semantic_intent_contract("How many orders have order_status equal to 'shipped'?", ["total_order_count"])
    assert "shipped" in c_ship.explicit_status_filters
    ok, err, expr = SQLValidator.validate("SELECT COUNT(*) FROM orders WHERE order_status = 'shipped'", dialect="postgresql")
    assert ok and expr is not None
    sem_ok, sem_err = SQLValidator.validate_semantic_contract(expr, c_ship)
    assert sem_ok, sem_err


@pytest.mark.asyncio
async def test_phase7_multistep_category_comparison_without_literal_quarter_word():
    q = "Compare merchandise revenue by product category across 2018-Q1 vs 2018-Q2 and identify the top 3 contributors."
    intent = classify_intent(q)
    assert intent.intent_type == "contribution_analysis"
    assert intent.comparison_periods == ["2018-Q1", "2018-Q2"]
    assert "product_category" in intent.dimensions

    schema_info = SchemaDiscoveryResult(
        dataset_id="olist_brazilian_ecommerce",
        dataset_version="1.0.0",
        catalog_version="2.0.0",
        dialect="postgresql",
        historical_date_coverage="2016-09-04 to 2018-10-17",
        relevant_tables=[],
    )
    plan = build_investigation_plan(intent, schema_info)
    assert plan.planner_mode == "deterministic_template"
    assert len(plan.steps) == 3

    report = await run_investigation_v2(q, dialect="postgresql")
    assert report["status"] == "completed"
    contrib = report["contribution_analysis"]
    assert contrib["reconciled"] is True
    assert contrib["reconciliation_delta"] == 0.0
    assert len(contrib["top_contributors"]) == 3
    assert contrib["top_contributors"][0]["group"] == "computers_accessories"


def test_phase7_daily_quota_error_is_non_transient():
    exc = RuntimeError(
        "429 RESOURCE_EXHAUSTED: GenerateRequestsPerDayPerProjectPerModel-FreeTier exceeded; "
        "Generate content requests per day limit exceeded on Free Tier."
    )
    is_transient, _ = classify_gemini_error(exc)
    assert is_transient is False
