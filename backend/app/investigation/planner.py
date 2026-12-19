import uuid
from typing import Dict, List, Set, Tuple
from app.investigation.models import (
    ExecutionBudget,
    IntentClassification,
    InvestigationPlan,
    PlanStep,
    SchemaDiscoveryResult,
)
from app.semantic.catalog_service import semantic_catalog_service


def validate_plan_dag(plan: InvestigationPlan) -> Tuple[bool, List[str]]:
    """
    Validates investigation plan constraints:
    - Budget limits (max 4 DB steps)
    - Valid metric IDs in Semantic Catalog
    - Valid dependency references (no missing IDs, no cycles)
    """
    errors: List[str] = []
    if len(plan.steps) == 0:
        errors.append("Investigation plan must contain at least 1 step.")
    if len(plan.steps) > plan.budget.max_db_steps:
        errors.append(
            f"Plan has {len(plan.steps)} steps, exceeding max_db_steps={plan.budget.max_db_steps}."
        )

    valid_metrics = {m.metric_id for m in semantic_catalog_service.list_metrics()}
    for m in plan.resolved_metrics:
        if m not in valid_metrics:
            errors.append(f"Unsupported metric referenced in plan: '{m}'.")

    step_ids = {s.step_id for s in plan.steps}
    if len(step_ids) != len(plan.steps):
        errors.append("Duplicate step_id detected in plan.")

    adj: Dict[str, List[str]] = {}
    for s in plan.steps:
        for dep in s.depends_on:
            if dep not in step_ids:
                errors.append(f"Step '{s.step_id}' depends on missing step '{dep}'.")
            if dep == s.step_id:
                errors.append(f"Step '{s.step_id}' cannot depend on itself.")
        adj[s.step_id] = list(s.depends_on)

    # Cycle detection (DFS 3-color)
    state: Dict[str, int] = {sid: 0 for sid in step_ids}  # 0=unvisited, 1=visiting, 2=done

    def has_cycle(node: str) -> bool:
        state[node] = 1
        for nxt in adj.get(node, []):
            if nxt not in state:
                continue
            if state[nxt] == 1:
                return True
            if state[nxt] == 0 and has_cycle(nxt):
                return True
        state[node] = 2
        return False

    for sid in step_ids:
        if state[sid] == 0 and has_cycle(sid):
            errors.append("Cyclic step dependency detected in investigation plan.")
            break

    return len(errors) == 0, errors


def build_investigation_plan(
    intent: IntentClassification,
    schema_info: SchemaDiscoveryResult,
    budget: ExecutionBudget | None = None,
) -> InvestigationPlan:
    """
    Stage 3: Constructs a bounded, DAG-validated InvestigationPlan.
    Uses a lightweight 1-step plan for simple queries and a deterministic
    3-step DAG for quarterly period comparisons + contribution analyses.
    """
    exec_budget = budget or ExecutionBudget()
    plan_id = f"plan_{uuid.uuid4().hex[:10]}"

    # Multi-step quarterly period comparison / contribution analysis
    if intent.intent_type in ("period_comparison", "contribution_analysis") and (
        "order_quarter" in intent.dimensions or intent.comparison_periods
    ):
        dim = "product_category" if "product_category" in intent.dimensions else "customer_state"
        dim_tables = (
            ["order_items", "products", "product_category_name_translation", "orders"]
            if dim == "product_category"
            else ["orders", "customers", "order_items"]
        )
        dim_joins = (
            ["orders -> order_items", "order_items -> products", "products -> product_category_name_translation"]
            if dim == "product_category"
            else ["orders -> customers", "orders -> order_items"]
        )
        steps = [
            PlanStep(
                step_id="step_1",
                title="Identify eligible complete calendar quarters",
                objective="Verify complete calendar quarters with >=3 months and >=100 orders/month.",
                step_type="eligibility_check",
                depends_on=[],
                required_tables=["orders"],
                approved_joins=[],
                time_period="2016-09 to 2018-10",
                expected_grain="calendar_quarter",
                expected_columns=["quarter_label", "months_present", "min_month_orders", "total_orders", "is_complete"],
                metric_ids=["total_order_count"],
                calculation_method="COUNT(DISTINCT order_id) grouped by year and quarter",
                completion_criteria="Returns quarterly completeness flags.",
                parameters={"min_monthly_orders": 100, "required_months": 3},
            ),
            PlanStep(
                step_id="step_2",
                title="Compute total merchandise revenue for comparison quarters",
                objective="Compute baseline and comparison quarter merchandise revenue totals.",
                step_type="period_totals",
                depends_on=["step_1"],
                required_tables=["orders", "order_items"],
                approved_joins=["orders -> order_items"],
                time_period=",".join(intent.comparison_periods or ["2018-Q1", "2018-Q2"]),
                expected_grain="calendar_quarter",
                expected_columns=["quarter_label", "total_orders", "merchandise_revenue"],
                metric_ids=["merchandise_revenue"],
                calculation_method="ROUND(SUM(order_items.price)::numeric, 2)",
                completion_criteria="Returns 2 quarter total rows with positive revenue.",
                parameters={"quarters": intent.comparison_periods or ["2018-Q1", "2018-Q2"]},
            ),
            PlanStep(
                step_id="step_3",
                title=f"Compute merchandise revenue by {dim} across comparison quarters",
                objective=f"Break down quarter-over-quarter merchandise revenue by {dim} for contribution reconciliation.",
                step_type="dimension_breakdown",
                depends_on=["step_1", "step_2"],
                required_tables=dim_tables,
                approved_joins=dim_joins,
                time_period=",".join(intent.comparison_periods or ["2018-Q1", "2018-Q2"]),
                expected_grain=f"{dim}, calendar_quarter",
                expected_columns=["dimension_value", "quarter_label", "merchandise_revenue"],
                metric_ids=["merchandise_revenue"],
                calculation_method="ROUND(SUM(order_items.price)::numeric, 2) grouped by dimension and quarter",
                completion_criteria="Group deltas sum to step_2 overall change within R$0.05.",
                parameters={"dimension": dim, "quarters": intent.comparison_periods or ["2018-Q1", "2018-Q2"]},
            ),
        ]
        plan = InvestigationPlan(
            plan_id=plan_id,
            objective=intent.business_objective,
            resolved_metrics=intent.resolved_metric_ids or ["merchandise_revenue"],
            time_windows=intent.comparison_periods or ["2018-Q1", "2018-Q2"],
            steps=steps,
            budget=exec_budget,
            completion_criteria="All 3 DAG steps succeed and dimension-level changes reconcile with overall quarter-over-quarter revenue change.",
            planner_mode="deterministic_template",
        )
        ok, errs = validate_plan_dag(plan)
        if not ok:
            raise ValueError(f"Invalid investigation plan: {'; '.join(errs)}")
        return plan

    # Bounded hybrid multi-metric DAG (e.g. comparing merchandise_revenue & gross_payment_volume independently)
    if len(intent.resolved_metric_ids) >= 2 and intent.intent_type in (
        "multi_step_investigation",
        "period_comparison",
        "simple_aggregation",
    ):
        metrics_by_id = {m.metric_id: m for m in semantic_catalog_service.list_metrics()}
        steps = []
        for idx, mid in enumerate(intent.resolved_metric_ids[: exec_budget.max_db_steps], start=1):
            m_obj = metrics_by_id.get(mid)
            req_tbls = m_obj.source_tables if m_obj else schema_info.relevant_tables
            steps.append(
                PlanStep(
                    step_id=f"step_{idx}",
                    title=f"Compute {mid.replace('_', ' ')} independently",
                    step_type="single_query",
                    depends_on=[],
                    required_tables=req_tbls,
                    approved_joins=m_obj.allowed_join_paths if m_obj else [],
                    expected_grain=", ".join(intent.dimensions) if intent.dimensions else "aggregate",
                    expected_columns=[],
                    metric_ids=[mid],
                    parameters={"metric_id": mid},
                )
            )
        plan = InvestigationPlan(
            plan_id=plan_id,
            objective=intent.business_objective,
            resolved_metrics=intent.resolved_metric_ids[: exec_budget.max_db_steps],
            time_windows=intent.time_windows,
            steps=steps,
            budget=exec_budget,
            completion_criteria="All independent metric steps execute without cross-grain join inflation.",
            planner_mode="hybrid_multi_metric",
        )
        ok, errs = validate_plan_dag(plan)
        if not ok:
            raise ValueError(f"Invalid hybrid investigation plan: {'; '.join(errs)}")
        return plan

    # Lightweight 1-step plan for simple aggregation, ranking, trend, statistical queries
    step = PlanStep(
        step_id="step_1",
        title="Execute single-step semantic analytical query",
        step_type="single_query",
        depends_on=[],
        required_tables=schema_info.relevant_tables,
        approved_joins=[r["relationship_id"] for r in schema_info.approved_relationships],
        expected_grain=", ".join(intent.dimensions) if intent.dimensions else "aggregate",
        expected_columns=[],
        metric_ids=intent.resolved_metric_ids,
        parameters={},
    )
    plan = InvestigationPlan(
        plan_id=plan_id,
        objective=intent.business_objective,
        resolved_metrics=intent.resolved_metric_ids,
        time_windows=intent.time_windows,
        steps=[step],
        budget=exec_budget,
        completion_criteria="Single validated read-only query executes and returns grounded results.",
        planner_mode="lightweight_one_step",
    )
    ok, errs = validate_plan_dag(plan)
    if not ok:
        raise ValueError(f"Invalid investigation plan: {'; '.join(errs)}")
    return plan
