"""
Phase 7 Task 7 — Metamorphic and Property-Based Analytical Invariant Tests.
Verifies paraphrases, filter reordering, top-N subset monotonicity, exhaustive partition
reconciliation, Decimal period arithmetic, join non-inflation, auth denial, and cache equivalence.
"""
from decimal import Decimal
import pytest

from app.investigation.intent_classifier import build_analytical_intent_ir, classify_intent
from app.investigation.models import AccessContext
from app.investigation.statistics import compute_contribution_analysis
from app.investigation.verifier import AnalyticalVerifier
from app.investigation.workflow_v2 import run_investigation_v2
from app.services.query_cache import safe_query_cache
from app.services.sql_agent import sql_agent
from app.services.sql_validator import SQLValidator


@pytest.mark.asyncio
async def test_metamorphic_paraphrase_and_filter_reordering_invariance():
    # Paraphrase invariance: Q4 2017 == 2017-Q4
    r1 = await sql_agent.ask("How many orders were placed in Q4 2017?", dialect="postgresql")
    r2 = await sql_agent.ask("How many orders were placed in 2017-Q4?", dialect="postgresql")
    assert r1["status"] == "success" and r2["status"] == "success"
    assert int(r1["records"][0]["total_orders"]) == int(r2["records"][0]["total_orders"]) == 17848

    # Filter reordering invariance: state + quarter in either order
    s1 = await sql_agent.ask("What is the total merchandise revenue in Bahia (BA) in 2018-Q1?", dialect="postgresql")
    s2 = await sql_agent.ask("In 2018-Q1, what is the total merchandise revenue in BA?", dialect="postgresql")
    assert s1["status"] == "success" and s2["status"] == "success"
    assert Decimal(str(s1["records"][0]["total_merchandise_revenue"])) == Decimal(str(s2["records"][0]["total_merchandise_revenue"]))


@pytest.mark.asyncio
async def test_metamorphic_top_n_monotonicity_and_exhaustive_partition_reconciliation():
    # Exhaustive partition: sum of state revenues in 2018-Q1 == scalar total revenue in 2018-Q1
    r_total = await sql_agent.ask("What is the total merchandise revenue in 2018-Q1?", dialect="postgresql")
    r_by_state = await sql_agent.ask("Show merchandise revenue by customer state in 2018-Q1", dialect="postgresql")
    assert r_total["status"] == "success" and r_by_state["status"] == "success"
    scalar_rev = Decimal(str(r_total["records"][0]["total_merchandise_revenue"]))
    grouped_sum = sum(Decimal(str(row["total_merchandise_revenue"])) for row in r_by_state["records"])
    assert abs(scalar_rev - grouped_sum) <= Decimal("0.05")

    # Top-N monotonicity: top 2 subset of top 5 subset of top 10
    r2 = await sql_agent.ask("Which top 2 customer states generated the highest merchandise revenue in 2018-Q1?", dialect="postgresql")
    r5 = await sql_agent.ask("Which top 5 customer states generated the highest merchandise revenue in 2018-Q1?", dialect="postgresql")
    r10 = await sql_agent.ask("Which top 10 customer states generated the highest merchandise revenue in 2018-Q1?", dialect="postgresql")
    g2 = [r["customer_state"] for r in r2["records"]]
    g5 = [r["customer_state"] for r in r5["records"]]
    g10 = [r["customer_state"] for r in r10["records"]]
    assert g5[:2] == g2
    assert g10[:5] == g5


def test_property_period_change_percentage_and_verifier_invariants():
    period_totals = [
        {"quarter_label": "2018-Q1", "merchandise_revenue": 1000.00},
        {"quarter_label": "2018-Q2", "merchandise_revenue": 1250.00},
    ]
    dim_rows = [
        {"dimension_value": "SP", "quarter_label": "2018-Q1", "merchandise_revenue": 600.00},
        {"dimension_value": "SP", "quarter_label": "2018-Q2", "merchandise_revenue": 900.00},
        {"dimension_value": "RJ", "quarter_label": "2018-Q1", "merchandise_revenue": 400.00},
        {"dimension_value": "RJ", "quarter_label": "2018-Q2", "merchandise_revenue": 350.00},
    ]
    c = compute_contribution_analysis("customer_state", period_totals, dim_rows, top_n=2)
    assert Decimal(str(c.overall_change)) == Decimal("1250.00") - Decimal("1000.00")
    assert c.overall_pct_change == 25.0
    assert c.reconciled is True
    assert c.reconciliation_delta == 0.0

    # Zero baseline denominator must yield None pct_change (never ZeroDivisionError)
    c_zero = compute_contribution_analysis(
        "customer_state",
        [{"quarter_label": "2018-Q1", "merchandise_revenue": 0.0}, {"quarter_label": "2018-Q2", "merchandise_revenue": 500.0}],
        [{"dimension_value": "SP", "quarter_label": "2018-Q2", "merchandise_revenue": 500.0}],
        top_n=2,
    )
    assert c_zero.overall_pct_change is None

    ir = build_analytical_intent_ir("Compare merchandise revenue by customer state across 2018-Q1 vs 2018-Q2 and identify top 2 contributors")
    assert AnalyticalVerifier.verify_intent_ir(ir)["verified"] is True


@pytest.mark.asyncio
async def test_metamorphic_join_safety_auth_denial_and_cache_equivalence():
    # Unsafe order_items + order_payments join must be blocked
    ok, err, _ = SQLValidator.validate(
        "SELECT SUM(oi.price), SUM(op.payment_value) FROM orders o JOIN order_items oi ON o.order_id = oi.order_id JOIN order_payments op ON o.order_id = op.order_id",
        dialect="postgresql",
    )
    assert not ok

    # Unauthorized dataset remains denied
    denied_ctx = AccessContext(
        user_id="meta-u",
        workspace_id="meta-ws",
        role="analyst",
        authorized_datasets=[],
        permissions=["investigation:create", "investigation:read"],
        enforced_auth=True,
    ).model_dump()
    with pytest.raises(PermissionError):
        await run_investigation_v2("What is total merchandise revenue in 2018-Q1?", access_context=denied_ctx, dialect="postgresql")

    # Cached == uncached equivalence
    safe_query_cache.invalidate_all()
    scope = {"workspace_id": "meta-ws-cache", "authorized_dataset_ids": ["olist_brazilian_ecommerce"]}
    cold = await sql_agent.ask("How many orders were placed in Q4 2017?", dialect="postgresql", cache_scope=scope)
    warm = await sql_agent.ask("How many orders were placed in Q4 2017?", dialect="postgresql", cache_scope=scope)
    assert cold["records"] == warm["records"]
    assert warm.get("cache_hit") is True
