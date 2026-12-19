"""
Phase 6.1–6.3 Regression Tests:
- Deterministic SQL compilation for supported metric/dimension/period/filter combinations
- SQLGlot semantic validation of unrequested order_status (<>, !=, NOT IN, =)
- Hybrid planner validation
"""
import pytest
from app.investigation.intent_classifier import build_semantic_intent_contract
from app.services.sql_agent import sql_agent
from app.services.sql_validator import SQLValidator


@pytest.mark.asyncio
async def test_phase6_1_rel_16_and_rel_20_deterministic_and_exact():
    c16 = build_semantic_intent_contract(
        "What is the total merchandise revenue and order count for computers_accessories in 2018-Q1?",
        resolved_metrics=["merchandise_revenue"],
    )
    res16 = await sql_agent.ask(
        "What is the total merchandise revenue and order count for computers_accessories in 2018-Q1?",
        dialect="postgresql",
        semantic_contract=c16,
    )
    assert res16["status"] == "success"
    assert res16["sql_source"] == "deterministic_compiled"
    assert res16["gemini_calls"] == 0
    assert float(res16["records"][0]["total_merchandise_revenue"]) == 269786.21
    assert int(res16["records"][0]["total_order_count"]) == 2032

    c20 = build_semantic_intent_contract(
        "What is the total merchandise revenue in Bahia (BA) in 2018-Q1?",
        resolved_metrics=["merchandise_revenue"],
    )
    res20 = await sql_agent.ask(
        "What is the total merchandise revenue in Bahia (BA) in 2018-Q1?",
        dialect="postgresql",
        semantic_contract=c20,
    )
    assert res20["status"] == "success"
    assert res20["sql_source"] == "deterministic_compiled"
    assert res20["gemini_calls"] == 0
    assert float(res20["records"][0]["total_merchandise_revenue"]) == 106023.70


def test_phase6_1_semantic_validator_blocks_unrequested_neq_and_not_in_status():
    contract = build_semantic_intent_contract(
        "What is the total merchandise revenue in Bahia (BA) in 2018-Q1?",
        resolved_metrics=["merchandise_revenue"],
    )
    for bad_sql in [
        "SELECT SUM(oi.price) FROM orders o JOIN order_items oi ON o.order_id = oi.order_id WHERE o.order_status <> 'canceled'",
        "SELECT SUM(oi.price) FROM orders o JOIN order_items oi ON o.order_id = oi.order_id WHERE o.order_status != 'canceled'",
        "SELECT SUM(oi.price) FROM orders o JOIN order_items oi ON o.order_id = oi.order_id WHERE o.order_status NOT IN ('canceled', 'unavailable')",
    ]:
        ok, err, expr = SQLValidator.validate(bad_sql, dialect="postgresql")
        assert ok and expr is not None
        sem_ok, sem_err = SQLValidator.validate_semantic_contract(expr, contract)
        assert not sem_ok
        assert "order_status" in (sem_err or "")

    # Explicit exclusion request MUST pass
    explicit_c = build_semantic_intent_contract(
        "What is the total merchandise revenue in BA in 2018-Q1 excluding canceled orders?",
        resolved_metrics=["merchandise_revenue"],
    )
    ok2, _, expr2 = SQLValidator.validate(
        "SELECT SUM(oi.price) FROM orders o JOIN order_items oi ON o.order_id = oi.order_id WHERE o.order_status <> 'canceled'",
        dialect="postgresql",
    )
    assert ok2 and expr2 is not None
    sem_ok2, _ = SQLValidator.validate_semantic_contract(expr2, explicit_c)
    assert sem_ok2


def test_phase6_2_hybrid_planner_and_evidence_integrity():
    from app.investigation.models import IntentClassification, SchemaDiscoveryResult
    from app.investigation.planner import build_investigation_plan
    from app.investigation.evidence import verify_report_numerical_integrity

    intent = IntentClassification(
        intent_type="multi_step_investigation",
        business_objective="Compare merchandise revenue and gross payment volume",
        requested_metrics=["merchandise_revenue", "gross_payment_volume"],
        resolved_metric_ids=["merchandise_revenue", "gross_payment_volume"],
        dimensions=[],
        requires_clarification=False,
    )
    schema = SchemaDiscoveryResult(
        dataset_id="olist_brazilian_ecommerce",
        dataset_version="1.0.0",
        catalog_version="2.0.0",
        dialect="postgresql",
        historical_date_coverage="2016-09-04 to 2018-10-17",
        relevant_tables=["orders", "order_items", "order_payments"],
    )
    plan = build_investigation_plan(intent, schema)
    assert plan.planner_mode == "hybrid_multi_metric"
    assert len(plan.steps) == 2
    assert plan.steps[0].depends_on == []
    assert plan.steps[1].depends_on == []

    # Evidence & numerical verification
    good_rep = {
        "step_results": {"step_3": {"status": "success"}},
        "evidence_records": [{"evidence_id": "ev_1", "step_id": "step_3"}],
        "contribution_analysis": {
            "previous_total": 2777422.51,
            "current_total": 2858289.74,
            "overall_change": 80867.23,
            "reconciliation_delta": 0.0,
            "reconciled": True,
            "top_contributors": [{"group": "SP", "absolute_change": 105815.03}],
        },
        "chart_configs": [{"data": [{"group": "SP", "absolute_change": 105815.03}]}],
    }
    res = verify_report_numerical_integrity(good_rep)
    assert res["verified"] is True
    assert res["checks_passed"] >= 4

    bad_rep = dict(good_rep)
    bad_rep["evidence_records"] = [{"evidence_id": "ev_bad", "step_id": "missing_step"}]
    res_bad = verify_report_numerical_integrity(bad_rep)
    assert res_bad["verified"] is False


def test_phase6_3_safe_query_cache_isolation_and_invalidation():
    from app.services.query_cache import SafeQueryCache

    cache = SafeQueryCache(max_entries=8, ttl_seconds=60)
    k_ws_a = cache.build_key(
        workspace_id="ws_a",
        authorized_dataset_ids=["olist_brazilian_ecommerce"],
        dataset_version="1.0.0",
        catalog_version="2.0.0",
        dialect="postgresql",
        semantic_intent={"metric_id": "total_order_count"},
        normalized_query="How many orders?",
        bound_params={},
        model_id="gemini-3.5-flash-lite",
        prompt_version="sql_agent_v2.1",
    )
    k_ws_b = cache.build_key(
        workspace_id="ws_b",
        authorized_dataset_ids=["olist_brazilian_ecommerce"],
        dataset_version="1.0.0",
        catalog_version="2.0.0",
        dialect="postgresql",
        semantic_intent={"metric_id": "total_order_count"},
        normalized_query="How many orders?",
        bound_params={},
        model_id="gemini-3.5-flash-lite",
        prompt_version="sql_agent_v2.1",
    )
    assert k_ws_a != k_ws_b
    cache.set(k_ws_a, {"status": "success", "records": [{"total_orders": 99441}]}, workspace_id="ws_a")
    # Failed results must never be cached
    cache.set("bad_key", {"status": "error", "records": []}, workspace_id="ws_a")
    assert cache.get("bad_key", expected_workspace_id="ws_a") is None
    # Cross-workspace read must miss
    assert cache.get(k_ws_a, expected_workspace_id="ws_b") is None
    # Same-workspace hit works
    hit = cache.get(k_ws_a, expected_workspace_id="ws_a")
    assert hit is not None and hit["records"][0]["total_orders"] == 99441
    # Invalidation clears workspace entries
    removed = cache.invalidate_workspace("ws_a")
    assert removed == 1
    assert cache.get(k_ws_a, expected_workspace_id="ws_a") is None
