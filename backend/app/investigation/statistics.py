from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple
from app.investigation.models import ContributionAnalysis, ContributionItem, StepExecutionResult
from app.services.pandas_analysis_service import pandas_analysis_service


def compute_contribution_analysis(
    dimension: str,
    period_totals_records: List[Dict[str, Any]],
    breakdown_records: List[Dict[str, Any]],
    top_n: int = 5,
) -> Optional[ContributionAnalysis]:
    """
    Deterministic Decimal-backed period-over-period & contribution analysis.
    Handles zero denominators, new/disappeared groups, and reconciles
    sum(group_changes) against overall_change.
    """
    if len(period_totals_records) < 2:
        return None

    sorted_periods = sorted(period_totals_records, key=lambda r: str(r.get("quarter_label", "")))
    prev_p = str(sorted_periods[0]["quarter_label"])
    curr_p = str(sorted_periods[-1]["quarter_label"])

    prev_total_dec = Decimal(str(sorted_periods[0].get("merchandise_revenue", 0) or 0))
    curr_total_dec = Decimal(str(sorted_periods[-1].get("merchandise_revenue", 0) or 0))
    overall_change_dec = curr_total_dec - prev_total_dec

    overall_pct: Optional[float] = None
    if prev_total_dec != Decimal("0"):
        overall_pct = round(float((overall_change_dec / prev_total_dec) * Decimal("100")), 2)

    group_map: Dict[str, Dict[str, Decimal]] = {}
    missing_count = 0
    for row in breakdown_records:
        grp = str(row.get("dimension_value") or "UNKNOWN")
        if grp.upper() in ("UNKNOWN", "NULL", ""):
            missing_count += 1
        qlbl = str(row.get("quarter_label", ""))
        val = Decimal(str(row.get("merchandise_revenue", 0) or 0))
        if grp not in group_map:
            group_map[grp] = {prev_p: Decimal("0.00"), curr_p: Decimal("0.00")}
        if qlbl == prev_p:
            group_map[grp][prev_p] += val
        elif qlbl == curr_p:
            group_map[grp][curr_p] += val

    items: List[ContributionItem] = []
    sum_changes_dec = Decimal("0.00")

    for grp, vals in group_map.items():
        pv = vals[prev_p]
        cv = vals[curr_p]
        chg = cv - pv
        sum_changes_dec += chg

        if pv == Decimal("0") and cv > Decimal("0"):
            status = "new_group"
            pct = None
        elif pv > Decimal("0") and cv == Decimal("0"):
            status = "disappeared_group"
            pct = -100.0
        elif pv == Decimal("0"):
            status = "zero_denominator"
            pct = None
        else:
            status = "continuing"
            pct = round(float((chg / pv) * Decimal("100")), 2)

        contrib_pct: Optional[float] = None
        if overall_change_dec != Decimal("0"):
            contrib_pct = round(float((chg / overall_change_dec) * Decimal("100")), 2)

        share_pct: Optional[float] = None
        if curr_total_dec != Decimal("0"):
            share_pct = round(float((cv / curr_total_dec) * Decimal("100")), 2)

        items.append(
            ContributionItem(
                group=grp,
                previous_value=float(round(pv, 2)),
                current_value=float(round(cv, 2)),
                absolute_change=float(round(chg, 2)),
                pct_change=pct,
                contribution_to_net_change_pct=contrib_pct,
                current_share_pct=share_pct,
                status=status,
            )
        )

    # Rank by |absolute_change| descending, deterministic alphabetical tie-breaker
    ranked = sorted(items, key=lambda x: (-abs(x.absolute_change), x.group))
    delta_dec = sum_changes_dec - overall_change_dec
    limit_n = max(1, min(int(top_n), 50))

    return ContributionAnalysis(
        dimension=dimension,
        previous_period=prev_p,
        current_period=curr_p,
        previous_total=float(round(prev_total_dec, 2)),
        current_total=float(round(curr_total_dec, 2)),
        overall_change=float(round(overall_change_dec, 2)),
        overall_pct_change=overall_pct,
        sum_of_group_changes=float(round(sum_changes_dec, 2)),
        reconciliation_delta=float(round(delta_dec, 2)),
        reconciled=abs(delta_dec) <= Decimal("0.05"),
        top_contributors=ranked[:limit_n],
        all_groups=ranked,
        missing_or_unattributed_count=missing_count,
    )


def run_deterministic_statistics(
    step_results: Dict[str, StepExecutionResult],
    dimension: str = "customer_state",
    top_n: int = 5,
) -> Tuple[Dict[str, Any], Optional[ContributionAnalysis]]:
    """Stage 7: Runs Pandas deterministic profiling and contribution reconciliation."""
    if "step_2" in step_results and "step_3" in step_results:
        s2 = step_results["step_2"]
        s3 = step_results["step_3"]
        contrib = None
        if s2.status in ("success", "truncated") and s3.status in ("success", "truncated"):
            contrib = compute_contribution_analysis(dimension, s2.records, s3.records, top_n=top_n)
        stats = pandas_analysis_service.analyze_query_results(s3.records, s3.columns) if s3.records else {}
        if s2.truncated or s3.truncated:
            stats["truncation_warning"] = "One or more result sets were truncated at max_rows; totals may be incomplete."
        return stats, contrib

    # Single-step statistics
    first_res = next(iter(step_results.values()), None)
    if first_res and first_res.records:
        stats = pandas_analysis_service.analyze_query_results(first_res.records, first_res.columns)
        if first_res.truncated:
            stats["truncation_warning"] = "Result set was truncated at max_rows; metrics reflect only retrieved rows."
        return stats, None

    return {"row_count": 0, "note": "No rows returned for statistical analysis."}, None
