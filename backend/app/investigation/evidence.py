import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple
from app.investigation.models import (
    ContributionAnalysis,
    EvidenceRecord,
    ExplainableInsights,
    SchemaDiscoveryResult,
    StepExecutionResult,
)
from app.services.insight_generator_service import insight_generator_service


def build_evidence_records(
    run_id: str,
    schema_info: SchemaDiscoveryResult,
    step_results: Dict[str, StepExecutionResult],
    contribution: Optional[ContributionAnalysis],
) -> List[EvidenceRecord]:
    """
    Creates inspectable EvidenceRecord entries linking every material numerical claim
    to its exact SQL step, result cell, metric version, dataset version, and catalog version.
    """
    records: List[EvidenceRecord] = []
    metric_id = (
        schema_info.approved_metrics[0]["metric_id"]
        if schema_info.approved_metrics
        else "merchandise_revenue"
    )
    metric_ver = (
        schema_info.approved_metrics[0].get("version", "2.0.0")
        if schema_info.approved_metrics
        else "2.0.0"
    )
    metric_unit = (
        schema_info.approved_metrics[0].get("unit", "BRL")
        if schema_info.approved_metrics
        else "BRL"
    )
    metric_formula = (
        schema_info.approved_metrics[0].get("postgres_formula" if schema_info.dialect == "postgresql" else "formula", "SUM(oi.price)")
        if schema_info.approved_metrics
        else "SUM(oi.price)"
    )

    if contribution and "step_2" in step_results and "step_3" in step_results:
        s2 = step_results["step_2"]
        s3 = step_results["step_3"]
        records.append(
            EvidenceRecord(
                evidence_id=f"ev_{uuid.uuid4().hex[:8]}",
                run_id=run_id,
                step_id="step_2",
                result_id=s2.result_id,
                metric_id="merchandise_revenue",
                metric_version="2.0.0",
                dataset_version=schema_info.dataset_version,
                catalog_version=schema_info.catalog_version,
                source_cell=f"period_totals[{contribution.previous_period}].merchandise_revenue",
                source_value=contribution.previous_total,
                applied_filters=s2.bound_params,
                time_period=contribution.previous_period,
                comparison_period=contribution.current_period,
                calculation_method="ROUND(SUM(order_items.price), 2)",
                unit="BRL",
                sql_statement=s2.sql,
                executed_at=s2.executed_at,
            )
        )
        records.append(
            EvidenceRecord(
                evidence_id=f"ev_{uuid.uuid4().hex[:8]}",
                run_id=run_id,
                step_id="step_2",
                result_id=s2.result_id,
                metric_id="merchandise_revenue",
                metric_version="2.0.0",
                dataset_version=schema_info.dataset_version,
                catalog_version=schema_info.catalog_version,
                source_cell=f"period_totals[{contribution.current_period}].merchandise_revenue",
                source_value=contribution.current_total,
                applied_filters=s2.bound_params,
                time_period=contribution.current_period,
                comparison_period=contribution.previous_period,
                calculation_method="ROUND(SUM(order_items.price), 2)",
                unit="BRL",
                sql_statement=s2.sql,
                executed_at=s2.executed_at,
            )
        )
        for c in contribution.top_contributors:
            records.append(
                EvidenceRecord(
                    evidence_id=f"ev_{uuid.uuid4().hex[:8]}",
                    run_id=run_id,
                    step_id="step_3",
                    result_id=s3.result_id,
                    metric_id="merchandise_revenue",
                    metric_version="2.0.0",
                    dataset_version=schema_info.dataset_version,
                    catalog_version=schema_info.catalog_version,
                    source_cell=f"{contribution.dimension}[{c.group}].absolute_change",
                    source_value={
                        "previous_value": c.previous_value,
                        "current_value": c.current_value,
                        "absolute_change": c.absolute_change,
                        "pct_change": c.pct_change,
                        "contribution_to_net_change_pct": c.contribution_to_net_change_pct,
                    },
                    applied_filters=s3.bound_params,
                    time_period=contribution.current_period,
                    comparison_period=contribution.previous_period,
                    calculation_method=f"group_change = current - previous ({contribution.ranking_rule})",
                    unit="BRL",
                    sql_statement=s3.sql,
                    executed_at=s3.executed_at,
                )
            )
        return records

    # Single-step evidence extraction (up to top 10 rows)
    for sid, res in step_results.items():
        if res.status not in ("success", "truncated"):
            continue
        for idx, row in enumerate(res.records[:10]):
            records.append(
                EvidenceRecord(
                    evidence_id=f"ev_{uuid.uuid4().hex[:8]}",
                    run_id=run_id,
                    step_id=sid,
                    result_id=res.result_id,
                    metric_id=metric_id,
                    metric_version=metric_ver,
                    dataset_version=schema_info.dataset_version,
                    catalog_version=schema_info.catalog_version,
                    source_cell=f"row[{idx}]",
                    source_value=row,
                    applied_filters=res.bound_params,
                    calculation_method=metric_formula,
                    unit=metric_unit,
                    sql_statement=res.sql,
                    executed_at=res.executed_at,
                )
            )
    return records


def extract_verified_numbers(
    step_results: Dict[str, StepExecutionResult],
    contribution: Optional[ContributionAnalysis],
    stats: Dict[str, Any],
) -> Set[str]:
    """Collects string representations of all verified numerical values for claim validation."""
    nums: Set[str] = set()

    def _add_val(v: Any):
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            nums.add(f"{v:.2f}")
            nums.add(f"{v:,.2f}")
            nums.add(str(v))
            nums.add(f"{round(v, 4)}")
            nums.add(f"{int(v)}" if float(v).is_integer() else f"{v:.1f}")

    for res in step_results.values():
        for row in res.records:
            for val in row.values():
                _add_val(val)

    if contribution:
        for v in (
            contribution.previous_total,
            contribution.current_total,
            contribution.overall_change,
            contribution.overall_pct_change,
            contribution.sum_of_group_changes,
            contribution.reconciliation_delta,
        ):
            _add_val(v)
        for item in contribution.all_groups:
            for v in (
                item.previous_value,
                item.current_value,
                item.absolute_change,
                item.pct_change,
                item.contribution_to_net_change_pct,
                item.current_share_pct,
            ):
                _add_val(v)

    return nums


def validate_numerical_claim(text: str, verified_numbers: Set[str]) -> Tuple[bool, List[str]]:
    """
    Checks large/decimal monetary or statistical numbers in a text claim against verified numbers.
    Returns (is_grounded, unverified_tokens).
    """
    # Match numbers with commas or decimals >= 2 digits (skip simple list indices like 1, 2, 5)
    candidates = re.findall(r"\b\d{1,3}(?:,\d{3})+(?:\.\d+)?\b|\b\d+\.\d{2,}\b", text)
    unverified = []
    for c in candidates:
        norm = c.replace(",", "")
        if c not in verified_numbers and norm not in verified_numbers:
            unverified.append(c)
    return len(unverified) == 0, unverified


async def generate_explainable_insights(
    question: str,
    schema_info: SchemaDiscoveryResult,
    step_results: Dict[str, StepExecutionResult],
    stats: Dict[str, Any],
    contribution: Optional[ContributionAnalysis],
    evidence_records: List[EvidenceRecord],
    deadline_monotonic: Optional[float] = None,
) -> ExplainableInsights:
    """
    Stage 8: Produces evidence-grounded insights separating verified empirical facts,
    statistical observations, possible explanations, recommendations, and limitations.
    """
    data_limitations = list(schema_info.data_quality_notes)
    if any(r.truncated for r in step_results.values()):
        data_limitations.append("One or more query results were truncated at the row limit; conclusions apply only to retrieved rows.")

    if contribution:
        # Check for incomplete 2018-Q3 in step_1
        s1 = step_results.get("step_1")
        if s1 and s1.records:
            incomplete_q = [r["quarter_label"] for r in s1.records if int(r.get("is_complete", 0)) == 0]
            if incomplete_q:
                data_limitations.append(
                    f"Incomplete/truncated quarters excluded by complete-quarter policy (requiring 3 months and >=100 orders/month): {', '.join(incomplete_q)}."
                )
        if contribution.missing_or_unattributed_count > 0:
            data_limitations.append(
                f"{contribution.missing_or_unattributed_count} dimension row(s) had missing/unattributed labels."
            )

        sign_word = "decreased" if contribution.overall_change < 0 else "increased"
        pct_str = f"{contribution.overall_pct_change:+.2f}%" if contribution.overall_pct_change is not None else "N/A (zero prior-period baseline)"
        direct_answer = (
            f"Comparing {contribution.previous_period} (R$ {contribution.previous_total:,.2f}) to "
            f"{contribution.current_period} (R$ {contribution.current_total:,.2f}), total merchandise revenue "
            f"{sign_word} by R$ {contribution.overall_change:,.2f} ({pct_str}). "
            f"The top 5 {contribution.dimension} contributors by absolute change are "
            + ", ".join(
                f"{c.group} (R$ {c.absolute_change:+,.2f})"
                for c in contribution.top_contributors
            )
            + "."
        )

        verified_findings = []
        ev_by_group = {
            e.source_cell: e.evidence_id
            for e in evidence_records
        }
        verified_findings.append(
            {
                "claim": (
                    f"Total merchandise revenue moved from R$ {contribution.previous_total:,.2f} in {contribution.previous_period} "
                    f"to R$ {contribution.current_total:,.2f} in {contribution.current_period} "
                    f"(net change: R$ {contribution.overall_change:+,.2f}, {pct_str})."
                ),
                "evidence_ids": [e.evidence_id for e in evidence_records if e.step_id == "step_2"],
            }
        )
        for c in contribution.top_contributors:
            c_pct = f"{c.pct_change:+.2f}%" if c.pct_change is not None else "N/A"
            contrib_str = f"{c.contribution_to_net_change_pct:.2f}% of net change" if c.contribution_to_net_change_pct is not None else "undefined net-change %"
            ev_id = ev_by_group.get(f"{contribution.dimension}[{c.group}].absolute_change")
            verified_findings.append(
                {
                    "claim": (
                        f"{c.group}: R$ {c.previous_value:,.2f} -> R$ {c.current_value:,.2f} "
                        f"(change: R$ {c.absolute_change:+,.2f}, {c_pct}; {contrib_str})."
                    ),
                    "evidence_ids": [ev_id] if ev_id else [],
                }
            )

        stat_obs = [
            f"Reconciliation check: sum of all {len(contribution.all_groups)} {contribution.dimension} changes = "
            f"R$ {contribution.sum_of_group_changes:+,.2f} vs overall change R$ {contribution.overall_change:+,.2f} "
            f"(delta: R$ {contribution.reconciliation_delta:.2f}, reconciled={contribution.reconciled}).",
            f"Ranking rule applied: {contribution.ranking_rule}.",
        ]

        return ExplainableInsights(
            direct_answer=direct_answer,
            executive_summary=direct_answer,
            verified_findings=verified_findings,
            statistical_observations=stat_obs,
            possible_explanations=[
                "Observed quarter-over-quarter shifts reflect differences in order volume and product mix across states; causal drivers (e.g., marketing spend or carrier disruptions) cannot be proven from Olist transactional tables alone."
            ],
            business_recommendations=[
                f"Prioritize regional retention and seller capacity audits in top-impact {contribution.dimension}s ({', '.join(c.group for c in contribution.top_contributors[:3])}).",
                "Monitor monthly order completeness before comparing recent quarters so truncated tail months (such as 2018-09) do not distort quarter-over-quarter baselines.",
            ],
            data_limitations=data_limitations,
            follow_up_questions=[
                f"Which product categories drove the change inside {contribution.top_contributors[0].group if contribution.top_contributors else 'SP'}?",
                "How did average order value and freight charges change across those same two quarters?",
            ],
        )

    # Single-step insight generation with deterministic numerical claim validation
    first_res = next(iter(step_results.values()), None)
    records = first_res.records if first_res else []
    sql_used = first_res.sql if first_res else ""
    if first_res and first_res.sql_source == "deterministic_compiled":
        # Deterministic compiled queries synthesize grounded insights without redundant Gemini latency
        if records:
            first_row = records[0]
            kv_pairs = ", ".join(
                f"{k.replace('_', ' ')}: {v:,.2f}" if isinstance(v, float) else f"{k.replace('_', ' ')}: {v:,}" if isinstance(v, int) else f"{k.replace('_', ' ')}: {v}"
                for k, v in first_row.items()
            )
            direct_ans = f"Deterministic catalog query ({len(records)} row(s)): {kv_pairs}."
        else:
            direct_ans = "Deterministic catalog query completed with 0 matching rows."
        ev_ids = [e.evidence_id for e in evidence_records[:5]]
        return ExplainableInsights(
            direct_answer=direct_ans,
            executive_summary=direct_ans,
            verified_findings=[{"claim": direct_ans, "evidence_ids": ev_ids}] if records else [],
            statistical_observations=[],
            possible_explanations=["Compiled directly from Semantic Catalog v2.0.0 definitions using parameterized SQL."],
            business_recommendations=[],
            data_limitations=data_limitations,
            follow_up_questions=[],
            rejected_claims=[],
        )

    ig = await insight_generator_service.generate_insights(
        question=question,
        sql=sql_used,
        records=records,
        analysis=stats,
    )

    verified_nums = extract_verified_numbers(step_results, contribution, stats)
    verified_findings = []
    rejected_claims = []
    ev_ids = [e.evidence_id for e in evidence_records[:5]]

    for raw_claim in ig.get("key_insights", []):
        ok, bad_nums = validate_numerical_claim(raw_claim, verified_nums)
        if ok:
            verified_findings.append({"claim": raw_claim, "evidence_ids": ev_ids})
        else:
            rejected_claims.append(f"Omitted unverified numerical claim ({bad_nums}): {raw_claim}")

    return ExplainableInsights(
        direct_answer=ig.get("direct_answer", ""),
        executive_summary=ig.get("direct_answer", ""),
        verified_findings=verified_findings,
        statistical_observations=[ig.get("trends_and_patterns", "")] if ig.get("trends_and_patterns") else [],
        possible_explanations=["Correlations and period movements are observational and do not establish causation without controlled experiments."],
        business_recommendations=ig.get("business_implications", []),
        data_limitations=data_limitations,
        follow_up_questions=ig.get("suggested_questions", []),
        rejected_claims=rejected_claims,
    )


def verify_report_numerical_integrity(report: Dict[str, Any]) -> Dict[str, Any]:
    """
    Deterministic Decimal-based post-execution verification of investigation reports:
      - Verifies contribution_analysis totals, deltas, and reconciliation delta
      - Verifies every EvidenceRecord references a valid executed step_id
      - Verifies chart values reconcile with contribution top_contributors when present
    """
    from decimal import Decimal

    issues: List[str] = []
    checks_passed = 0

    step_results = report.get("step_results") or {}
    evidence_records = report.get("evidence_records") or []
    for ev in evidence_records:
        sid = ev.get("step_id")
        if sid not in step_results:
            issues.append(f"EvidenceRecord '{ev.get('evidence_id')}' references missing step '{sid}'.")
        else:
            checks_passed += 1

    contrib = report.get("contribution_analysis")
    if contrib:
        prev_t = Decimal(str(contrib.get("previous_total", 0)))
        curr_t = Decimal(str(contrib.get("current_total", 0)))
        overall_c = Decimal(str(contrib.get("overall_change", 0)))
        if abs((curr_t - prev_t) - overall_c) > Decimal("0.02"):
            issues.append(f"Overall change mismatch: {curr_t} - {prev_t} != {overall_c}")
        else:
            checks_passed += 1

        rec_delta = abs(Decimal(str(contrib.get("reconciliation_delta", 0))))
        if contrib.get("reconciled") and rec_delta > Decimal("0.01"):
            issues.append(f"Marked reconciled despite delta {rec_delta}")
        else:
            checks_passed += 1

        charts = report.get("chart_configs") or []
        top_groups = {g["group"]: Decimal(str(g["absolute_change"])) for g in (contrib.get("top_contributors") or [])}
        for ch in charts:
            for pt in (ch.get("data") or []):
                grp = pt.get("group") or pt.get("name")
                if grp in top_groups and "absolute_change" in pt:
                    if abs(Decimal(str(pt["absolute_change"])) - top_groups[grp]) > Decimal("0.02"):
                        issues.append(f"Chart value mismatch for group '{grp}'")
                    else:
                        checks_passed += 1

    return {
        "verified": len(issues) == 0,
        "checks_passed": checks_passed,
        "issues": issues,
    }
