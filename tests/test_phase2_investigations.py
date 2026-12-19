from unittest.mock import AsyncMock, patch
import pytest

from app.investigation.evidence import validate_numerical_claim
from app.investigation.intent_classifier import classify_intent
from app.investigation.models import (
    ExecutionBudget,
    InvestigationPlan,
    PlanStep,
    RunStatus,
    validate_transition,
)
from app.investigation.planner import validate_plan_dag
from app.investigation.statistics import compute_contribution_analysis
from app.investigation.workflow_v2 import run_investigation_v2
from app.services.gemini_client import classify_gemini_error, gemini_service
from app.services.sql_agent import sql_agent
from app.services.sql_executor import sql_executor
from app.services.sql_validator import sql_validator


def test_intent_classification_scenarios():
    # Simple merchandise revenue
    i1 = classify_intent("Show total merchandise revenue")
    assert "merchandise_revenue" in i1.resolved_metric_ids
    assert i1.requires_clarification is False

    # Scenario C: Unsupported profit margin
    i_unsup = classify_intent("What is the net profit margin?")
    assert i_unsup.intent_type == "unsupported_request"
    assert "cost" in (i_unsup.unsupported_reason or "").lower()

    # Historical time ambiguity ("last quarter")
    i_time = classify_intent("Show revenue last quarter")
    assert i_time.requires_clarification is True
    assert len(i_time.clarification_questions) >= 1

    # Scenario B: Ambiguous revenue performance
    i_ambig = classify_intent("Show our revenue performance.")
    assert i_ambig.requires_clarification is True


def test_plan_dag_validation_cycles_missing_and_budget():
    # Cycle detection
    cyclic_plan = InvestigationPlan(
        plan_id="p_cyc",
        objective="Test cycle",
        resolved_metrics=["merchandise_revenue"],
        steps=[
            PlanStep(step_id="s1", title="S1", step_type="single_query", depends_on=["s2"], expected_grain="order"),
            PlanStep(step_id="s2", title="S2", step_type="single_query", depends_on=["s1"], expected_grain="order"),
        ],
    )
    ok, errs = validate_plan_dag(cyclic_plan)
    assert ok is False
    assert any("Cyclic" in e for e in errs)

    # Missing dependency
    missing_dep = InvestigationPlan(
        plan_id="p_miss",
        objective="Test missing",
        resolved_metrics=["merchandise_revenue"],
        steps=[PlanStep(step_id="s1", title="S1", step_type="single_query", depends_on=["s99"], expected_grain="order")],
    )
    ok2, errs2 = validate_plan_dag(missing_dep)
    assert ok2 is False
    assert any("missing" in e for e in errs2)

    # Budget exceeded (>4 steps)
    over_budget = InvestigationPlan(
        plan_id="p_over",
        objective="Test budget",
        resolved_metrics=["merchandise_revenue"],
        budget=ExecutionBudget(max_db_steps=4),
        steps=[
            PlanStep(step_id=f"s{i}", title=f"S{i}", step_type="single_query", expected_grain="order")
            for i in range(5)
        ],
    )
    ok3, errs3 = validate_plan_dag(over_budget)
    assert ok3 is False
    assert any("exceeding" in e for e in errs3)


def test_sql_validator_writable_cte_and_system_catalog_blocked():
    writable_cte = "WITH del AS (DELETE FROM orders RETURNING order_id) SELECT * FROM del"
    ok, err, _ = sql_validator.validate(writable_cte, dialect="postgresql")
    assert ok is False
    assert "Forbidden" in (err or "")

    sys_cat = "SELECT * FROM pg_catalog.pg_roles"
    ok_sys, err_sys, _ = sql_validator.validate(sys_cat, dialect="postgresql")
    assert ok_sys is False
    assert "system catalog" in (err_sys or "").lower()


def test_gemini_error_classification_503_vs_401():
    t_503, _ = classify_gemini_error(RuntimeError("503 UNAVAILABLE: high demand"))
    assert t_503 is True
    t_401, _ = classify_gemini_error(RuntimeError("401 UNAUTHENTICATED: invalid api key"))
    assert t_401 is False


@pytest.mark.asyncio
async def test_scenario_e_transient_503_transparent_fallback():
    with patch.object(
        gemini_service,
        "generate_text",
        new=AsyncMock(side_effect=RuntimeError("503 UNAVAILABLE: high demand")),
    ):
        res = await sql_agent.ask("What is the total number of orders in the database?", dialect="sqlite")
        assert res["status"] == "success"
        assert res["fallback_used"] is True
        assert res["sql_source"] == "deterministic_fallback"
        assert "503" in (res["fallback_reason"] or "")
        assert res["records"][0]["total_orders"] == 99441


def test_scenario_i_zero_denominator_and_contribution_reconciliation():
    period_totals = [
        {"quarter_label": "2018-Q1", "merchandise_revenue": 1000.0},
        {"quarter_label": "2018-Q2", "merchandise_revenue": 1250.0},
    ]
    breakdown = [
        {"dimension_value": "SP", "quarter_label": "2018-Q1", "merchandise_revenue": 1000.0},
        {"dimension_value": "SP", "quarter_label": "2018-Q2", "merchandise_revenue": 1100.0},
        {"dimension_value": "AC", "quarter_label": "2018-Q1", "merchandise_revenue": 0.0},
        {"dimension_value": "AC", "quarter_label": "2018-Q2", "merchandise_revenue": 150.0},
    ]
    ca = compute_contribution_analysis("customer_state", period_totals, breakdown)
    assert ca is not None
    assert ca.overall_change == 250.0
    assert ca.reconciled is True
    assert ca.reconciliation_delta == 0.0
    ac = next(g for g in ca.all_groups if g.group == "AC")
    assert ac.status == "new_group"
    assert ac.pct_change is None  # Zero denominator must NOT fabricate percentage change


def test_numerical_claim_validation_and_truncation():
    ok_good, bad1 = validate_numerical_claim("Revenue was R$ 1,258,681.34.", {"1,258,681.34", "1258681.34"})
    assert ok_good is True and bad1 == []

    ok_bad, bad2 = validate_numerical_claim("Revenue was R$ 99,999.99.", {"1,258,681.34"})
    assert ok_bad is False and "99,999.99" in bad2

    trunc_res = sql_executor.execute_query("SELECT order_id FROM orders", max_rows=5, dialect="sqlite")
    assert trunc_res["status"] == "success"
    assert trunc_res["row_count"] == 5
    assert trunc_res["truncated"] is True


def test_run_status_transitions():
    assert validate_transition(RunStatus.ACCEPTED, RunStatus.RUNNING) is True
    assert validate_transition(RunStatus.COMPLETED, RunStatus.RUNNING) is False


@pytest.mark.asyncio
async def test_flagship_investigation_and_scenarios_sqlite():
    # Flagship quarterly state contribution investigation (deterministic 3-step DAG on SQLite)
    flagship = await run_investigation_v2(
        "Compare merchandise revenue across the last two complete calendar quarters available in the Olist dataset. "
        "Identify the five customer states that contributed most to the change and explain the findings with supporting evidence.",
        dialect="sqlite",
    )
    assert flagship["status"] == "completed"
    assert flagship["comparison_periods"] == ["2018-Q1", "2018-Q2"]
    ca = flagship["contribution_analysis"]
    assert ca["reconciled"] is True
    assert len(ca["top_contributors"]) == 5
    assert len(flagship["evidence_records"]) >= 7
    assert len(flagship["stage_telemetry"]) == 9

    # Scenario D: Category comparison
    cat_rep = await run_investigation_v2(
        "Compare merchandise revenue by product category across two complete historical quarters and identify the categories contributing most to the change.",
        dialect="sqlite",
    )
    assert cat_rep["status"] == "completed"
    assert cat_rep["contribution_analysis"]["dimension"] == "product_category"
    assert cat_rep["contribution_analysis"]["reconciled"] is True

    # Scenario F: Failed dependency stops downstream step_3 -> partial
    partial_rep = await run_investigation_v2(
        "Compare merchandise revenue across the last two complete calendar quarters.",
        dialect="sqlite",
        simulate_fail_step_id="step_2",
    )
    assert partial_rep["status"] == "partial"
    assert partial_rep["step_results"]["step_3"]["status"] == "skipped_dependency"

    # Scenario G: Pre-cancelled run
    cancelled_rep = await run_investigation_v2(
        "Compare merchandise revenue across the last two complete calendar quarters.",
        dialect="sqlite",
        pre_cancelled=True,
    )
    assert cancelled_rep["status"] == "cancelled"

    # Scenario C: Unsupported metric via full workflow
    denied_rep = await run_investigation_v2("What is the net profit margin?", dialect="sqlite")
    assert denied_rep["status"] == "denied"
