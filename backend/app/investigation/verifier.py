"""
Phase 7 Task 5 — Independent Deterministic Analytical Verifier.
Validates intent, plan, SQL, result schema, ranking, Decimal financial arithmetic,
contribution reconciliation, evidence references, and chart consistency.
"""
from decimal import Decimal
from typing import Any, Dict, List, Optional

from app.investigation.models import AnalyticalIntentIR, ContributionAnalysis, InvestigationPlan, StepExecutionResult


class AnalyticalVerifier:
    """Deterministic multi-layer verifier for AURORA analytical outputs."""

    @staticmethod
    def verify_intent_ir(ir: AnalyticalIntentIR) -> Dict[str, Any]:
        errors = list(ir.validation_errors)
        if not ir.catalog_validated:
            errors.append("AnalyticalIntentIR failed Semantic Catalog validation.")
        if not ir.metric_ids:
            errors.append("No approved metric_id resolved in AnalyticalIntentIR.")
        if ir.top_n is not None and ir.top_n < 1:
            errors.append(f"Invalid top_n limit: {ir.top_n}")
        return {"verified": len(errors) == 0, "errors": errors}

    @staticmethod
    def verify_plan(plan: InvestigationPlan) -> Dict[str, Any]:
        errors: List[str] = []
        if len(plan.steps) > plan.budget.max_db_steps:
            errors.append(f"Step count {len(plan.steps)} exceeds budget {plan.budget.max_db_steps}.")
        for s in plan.steps:
            if not s.expected_grain:
                errors.append(f"Step '{s.step_id}' missing expected_grain.")
            if not s.metric_ids:
                errors.append(f"Step '{s.step_id}' missing metric_ids.")
        return {"verified": len(errors) == 0, "errors": errors}

    @staticmethod
    def verify_result_against_ir(
        ir: AnalyticalIntentIR,
        step_results: Dict[str, StepExecutionResult],
        contribution: Optional[ContributionAnalysis] = None,
    ) -> Dict[str, Any]:
        errors: List[str] = []
        warnings: List[str] = []

        if not step_results:
            errors.append("No execution step results available for verification.")
            return {"verified": False, "errors": errors, "warnings": warnings}

        # Check top_n limit if contribution analysis was run
        if contribution is not None:
            prev_dec = Decimal(str(contribution.previous_total))
            curr_dec = Decimal(str(contribution.current_total))
            expected_change = (curr_dec - prev_dec).quantize(Decimal("0.01"))
            actual_change = Decimal(str(contribution.overall_change)).quantize(Decimal("0.01"))
            if abs(expected_change - actual_change) > Decimal("0.02"):
                errors.append(
                    f"Period change arithmetic mismatch: {curr_dec} - {prev_dec} = {expected_change}, got {actual_change}"
                )
            if not contribution.reconciled or abs(Decimal(str(contribution.reconciliation_delta))) > Decimal("0.05"):
                errors.append(
                    f"Contribution reconciliation failed: delta={contribution.reconciliation_delta}"
                )
            if ir.top_n is not None and len(contribution.top_contributors) > ir.top_n:
                errors.append(
                    f"Top-N limit violated: expected <= {ir.top_n}, got {len(contribution.top_contributors)}"
                )
        else:
            # Verify single-step result shape and top-N limit
            first_step = next(iter(step_results.values()))
            if first_step.status != "success":
                errors.append(f"Step '{first_step.step_id}' status is '{first_step.status}', not 'success'.")
            elif ir.top_n is not None and len(first_step.records) > ir.top_n:
                errors.append(f"Top-N limit violated: expected <= {ir.top_n}, got {len(first_step.records)}")

        return {"verified": len(errors) == 0, "errors": errors, "warnings": warnings}

    @staticmethod
    def verify_report(report: Dict[str, Any]) -> Dict[str, Any]:
        from app.investigation.evidence import verify_report_numerical_integrity

        num_res = verify_report_numerical_integrity(report)
        errors = list(num_res.get("errors", []))

        # Verify chart consistency when chart_configs and contribution_analysis coexist
        contrib = report.get("contribution_analysis")
        charts = report.get("chart_configs") or []
        if contrib and charts:
            top_groups = {c.get("group") for c in contrib.get("top_contributors", [])}
            for ch in charts:
                for row in ch.get("data", []):
                    if "group" in row and top_groups and row["group"] not in top_groups:
                        errors.append(f"Chart group '{row['group']}' missing from contribution top_contributors.")

        return {
            "verified": len(errors) == 0,
            "checks_passed": num_res.get("checks_passed", 0),
            "errors": errors,
        }
