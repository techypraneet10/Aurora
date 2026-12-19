"""
Phase 6 Closure Regression Tests:
- Multi-step contribution analysis (Top 2, Top 5, Top 10, fewer groups, ties, positive/negative,
  missing groups, zero overall change, full reconciliation independent of top_n)
- Re-execution of p6_21 & p6_22 via evaluation runner
"""
import pytest
from app.investigation.statistics import compute_contribution_analysis
from app.evaluation.runner import evaluate_single_case, load_evaluation_split


def _sample_periods(prev_tot: float = 1000.0, curr_tot: float = 1100.0):
    return [
        {"quarter_label": "2018-Q1", "merchandise_revenue": prev_tot},
        {"quarter_label": "2018-Q2", "merchandise_revenue": curr_tot},
    ]


def test_multistep_top_n_variants_and_full_reconciliation():
    breakdown = [
        {"dimension_value": "SP", "quarter_label": "2018-Q1", "merchandise_revenue": 500.0},
        {"dimension_value": "SP", "quarter_label": "2018-Q2", "merchandise_revenue": 650.0},  # +150
        {"dimension_value": "MG", "quarter_label": "2018-Q1", "merchandise_revenue": 300.0},
        {"dimension_value": "MG", "quarter_label": "2018-Q2", "merchandise_revenue": 220.0},  # -80
        {"dimension_value": "RJ", "quarter_label": "2018-Q1", "merchandise_revenue": 200.0},
        {"dimension_value": "RJ", "quarter_label": "2018-Q2", "merchandise_revenue": 230.0},  # +30
    ]
    for n, expected_len in [(2, 2), (5, 3), (10, 3)]:
        res = compute_contribution_analysis("customer_state", _sample_periods(1000.0, 1100.0), breakdown, top_n=n)
        assert res is not None
        assert len(res.top_contributors) == expected_len
        assert len(res.all_groups) == 3
        assert res.overall_change == 100.0
        assert res.sum_of_group_changes == 100.0
        assert res.reconciliation_delta == 0.0
        assert res.reconciled is True


def test_multistep_ties_missing_groups_and_zero_overall_change():
    # Tied changes (+50 and -50) -> overall_change == 0.0, plus missing/unattributed group
    breakdown = [
        {"dimension_value": "BA", "quarter_label": "2018-Q1", "merchandise_revenue": 100.0},
        {"dimension_value": "BA", "quarter_label": "2018-Q2", "merchandise_revenue": 150.0},  # +50
        {"dimension_value": "AL", "quarter_label": "2018-Q1", "merchandise_revenue": 150.0},
        {"dimension_value": "AL", "quarter_label": "2018-Q2", "merchandise_revenue": 100.0},  # -50
        {"dimension_value": None, "quarter_label": "2018-Q1", "merchandise_revenue": 50.0},
        {"dimension_value": None, "quarter_label": "2018-Q2", "merchandise_revenue": 50.0},
    ]
    res = compute_contribution_analysis("customer_state", _sample_periods(300.0, 300.0), breakdown, top_n=5)
    assert res is not None
    assert res.overall_change == 0.0
    assert res.reconciled is True
    assert res.missing_or_unattributed_count >= 1
    # Tied |50| sorted alphabetically: AL before BA
    assert res.top_contributors[0].group == "AL"
    assert res.top_contributors[1].group == "BA"
    assert res.top_contributors[0].contribution_to_net_change_pct is None


@pytest.mark.asyncio
async def test_p6_21_and_p6_22_regression_pass():
    import json
    from pathlib import Path
    from app.evaluation.models import EvaluationCase

    p = Path(__file__).resolve().parent.parent / "docs" / "v2" / "evaluation" / "aurora_eval_v2_phase6_fresh.jsonl"
    cases = [EvaluationCase(**json.loads(line)) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]
    targets = [c for c in cases if c.case_id in ("p6_21", "p6_22")]
    assert len(targets) == 2
    for c in targets:
        r = await evaluate_single_case(c, clear_cache=True)
        assert r.passed, f"{c.case_id} failed: {r.failure_reason}"
