from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Literal, Optional
from typing_extensions import TypedDict
from pydantic import BaseModel, Field


class RunStatus(str, Enum):
    ACCEPTED = "accepted"
    NEEDS_CLARIFICATION = "needs_clarification"
    RUNNING = "running"
    COMPLETED = "completed"
    PARTIAL = "partial"
    DENIED = "denied"
    FAILED = "failed"
    CANCELLED = "cancelled"


VALID_TRANSITIONS: Dict[RunStatus, set[RunStatus]] = {
    RunStatus.ACCEPTED: {RunStatus.RUNNING, RunStatus.NEEDS_CLARIFICATION, RunStatus.DENIED, RunStatus.CANCELLED, RunStatus.FAILED},
    RunStatus.NEEDS_CLARIFICATION: {RunStatus.RUNNING, RunStatus.CANCELLED, RunStatus.FAILED},
    RunStatus.RUNNING: {RunStatus.COMPLETED, RunStatus.PARTIAL, RunStatus.DENIED, RunStatus.FAILED, RunStatus.CANCELLED},
    RunStatus.COMPLETED: set(),
    RunStatus.PARTIAL: set(),
    RunStatus.DENIED: set(),
    RunStatus.FAILED: set(),
    RunStatus.CANCELLED: set(),
}


def validate_transition(current: RunStatus, target: RunStatus) -> bool:
    return target in VALID_TRANSITIONS.get(current, set())


class AccessContext(BaseModel):
    """Server-derived access context passed into LangGraph stages."""
    principal_id: str = "local_dev_analyst"
    workspace_id: str = "ws_default"
    role: str = "analyst"
    environment: str = "local_development"
    authorized_datasets: List[str] = Field(default_factory=lambda: ["olist_brazilian_ecommerce"])
    permissions: List[str] = Field(default_factory=list)
    allowed_classifications: List[str] = Field(
        default_factory=lambda: ["public_catalog", "public_reference", "internal_analytics", "pii_pseudonymized"]
    )
    enforced_auth: bool = False


IntentType = Literal[
    "simple_aggregation",
    "ranking",
    "trend_analysis",
    "period_comparison",
    "contribution_analysis",
    "statistical_analysis",
    "multi_step_investigation",
    "ambiguous_request",
    "unsupported_request",
    "non_analytics_request",
]


class ClarificationOption(BaseModel):
    key: str
    label: str
    options: List[str]
    recommended: Optional[str] = None


class SemanticIntentContract(BaseModel):
    """Typed semantic contract governing SQL generation, deterministic compilation, and validation."""
    metric_id: Optional[str] = None
    metric_version: str = "2.0.0"
    requested_dimensions: List[str] = Field(default_factory=list)
    expected_grain: str = "scalar"
    required_filters: List[str] = Field(default_factory=list)
    explicitly_requested_filters: List[str] = Field(default_factory=list)
    explicit_status_filters: List[str] = Field(default_factory=list)
    prohibited_unrequested_filters: List[str] = Field(default_factory=list)
    explicit_delivered_requested: bool = False
    allow_distinct_review_id: bool = False
    approved_timestamp_column: str = "order_purchase_timestamp"
    date_boundary_policy: str = "inclusive_start_exclusive_end"
    time_window: Optional[str] = None
    aggregation_function: Optional[str] = None
    allowed_join_paths: List[str] = Field(default_factory=list)
    expected_result_shape: str = "table"
    currency: str = "BRL"
    assumptions: List[str] = Field(default_factory=list)


class AnalyticalIntentIR(BaseModel):
    """Strongly typed, catalog-validated Analytical Intermediate Representation (Phase 7)."""
    analytical_objective: str
    metric_ids: List[str] = Field(default_factory=list)
    metric_versions: Dict[str, str] = Field(default_factory=dict)
    dimensions: List[str] = Field(default_factory=list)
    aggregation_operations: Dict[str, str] = Field(default_factory=dict)
    explicit_filters: Dict[str, Any] = Field(default_factory=dict)
    approved_timestamp_column: str = "order_purchase_timestamp"
    date_start_inclusive: Optional[str] = None
    date_end_exclusive: Optional[str] = None
    comparison_periods: List[str] = Field(default_factory=list)
    ranking_method: Optional[Literal["value", "absolute_change", "share"]] = None
    ranking_direction: Optional[Literal["DESC", "ASC"]] = None
    top_n: Optional[int] = Field(default=None, ge=1, le=500)
    join_relationships: List[str] = Field(default_factory=list)
    expected_result_grain: str = "scalar"
    null_handling: str = "COALESCE(dimension, 'Unknown')"
    currency: str = "BRL"
    units: Dict[str, str] = Field(default_factory=dict)
    calculation_methods: Dict[str, str] = Field(default_factory=dict)
    requires_reconciliation: bool = False
    expected_output_schema: List[str] = Field(default_factory=list)
    operator_pipeline: List[str] = Field(default_factory=list)
    catalog_validated: bool = True
    validation_errors: List[str] = Field(default_factory=list)


class IntentClassification(BaseModel):
    intent_type: IntentType
    business_objective: str
    requested_metrics: List[str] = Field(default_factory=list)
    resolved_metric_ids: List[str] = Field(default_factory=list)
    dimensions: List[str] = Field(default_factory=list)
    filters: Dict[str, Any] = Field(default_factory=dict)
    time_windows: List[str] = Field(default_factory=list)
    comparison_periods: List[str] = Field(default_factory=list)
    desired_output: str = "table_and_chart"
    requires_clarification: bool = False
    clarification_reason: Optional[str] = None
    clarification_questions: List[ClarificationOption] = Field(default_factory=list)
    unsupported_reason: Optional[str] = None


class SchemaDiscoveryResult(BaseModel):
    dataset_id: str
    dataset_version: str
    catalog_version: str
    dialect: str
    historical_date_coverage: str
    relevant_tables: List[str]
    table_grains: Dict[str, str] = Field(default_factory=dict)
    approved_metrics: List[Dict[str, Any]] = Field(default_factory=list)
    approved_relationships: List[Dict[str, Any]] = Field(default_factory=list)
    data_quality_notes: List[str] = Field(default_factory=list)
    drift_detected: bool = False
    prompt_context: str = ""


class ExecutionBudget(BaseModel):
    max_db_steps: int = 4
    max_rows_per_step: int = 500
    max_correction_per_step: int = 1
    max_total_gemini_calls: int = 8
    investigation_deadline_s: float = 90.0


class PlanStep(BaseModel):
    step_id: str
    title: str
    objective: Optional[str] = None
    step_type: Literal["eligibility_check", "period_totals", "dimension_breakdown", "single_query", "custom_sql"]
    depends_on: List[str] = Field(default_factory=list)
    required_tables: List[str] = Field(default_factory=list)
    approved_joins: List[str] = Field(default_factory=list)
    filters: Dict[str, Any] = Field(default_factory=dict)
    time_period: Optional[str] = None
    expected_grain: str
    expected_columns: List[str] = Field(default_factory=list)
    metric_ids: List[str] = Field(default_factory=list)
    calculation_method: Optional[str] = None
    completion_criteria: str = "Step returns valid rows matching expected schema and grain."
    parameters: Dict[str, Any] = Field(default_factory=dict)


class InvestigationPlan(BaseModel):
    plan_id: str
    objective: str
    resolved_metrics: List[str]
    time_windows: List[str] = Field(default_factory=list)
    steps: List[PlanStep]
    budget: ExecutionBudget = Field(default_factory=ExecutionBudget)
    completion_criteria: str = "All planned steps succeed and results are reconciled."
    planner_mode: Literal["lightweight_one_step", "deterministic_template", "hybrid_multi_metric", "gemini_structured"] = "lightweight_one_step"


class ValidationVerdict(BaseModel):
    step_id: str
    is_valid: bool
    dialect: str
    referenced_tables: List[str] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


class StepExecutionResult(BaseModel):
    step_id: str
    result_id: str
    status: Literal["success", "empty", "truncated", "timed_out", "cancelled", "failed", "skipped_dependency"]
    sql: str = ""
    bound_params: Dict[str, Any] = Field(default_factory=dict)
    sql_source: Literal["gemini_generated", "gemini_corrected", "deterministic_compiled", "deterministic_fallback", "none"] = "none"
    fallback_reason: Optional[str] = None
    retry_count: int = 0
    correction_attempts: int = 0
    columns: List[str] = Field(default_factory=list)
    records: List[Dict[str, Any]] = Field(default_factory=list)
    row_count: int = 0
    truncated: bool = False
    execution_time_ms: float = 0.0
    error: Optional[str] = None
    error_category: Optional[str] = None
    executed_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ContributionItem(BaseModel):
    group: str
    previous_value: float
    current_value: float
    absolute_change: float
    pct_change: Optional[float] = None
    contribution_to_net_change_pct: Optional[float] = None
    current_share_pct: Optional[float] = None
    status: Literal["continuing", "new_group", "disappeared_group", "zero_denominator"] = "continuing"


class ContributionAnalysis(BaseModel):
    dimension: str
    previous_period: str
    current_period: str
    previous_total: float
    current_total: float
    overall_change: float
    overall_pct_change: Optional[float] = None
    sum_of_group_changes: float
    reconciliation_delta: float
    reconciled: bool
    ranking_rule: str = "Ranked by absolute magnitude of change (|current_value - previous_value|) descending"
    top_contributors: List[ContributionItem] = Field(default_factory=list)
    all_groups: List[ContributionItem] = Field(default_factory=list)
    missing_or_unattributed_count: int = 0


class EvidenceRecord(BaseModel):
    evidence_id: str
    run_id: str
    step_id: str
    result_id: str
    metric_id: str
    metric_version: str
    dataset_version: str
    catalog_version: str
    source_cell: str
    source_value: Any
    applied_filters: Dict[str, Any] = Field(default_factory=dict)
    time_period: Optional[str] = None
    comparison_period: Optional[str] = None
    calculation_method: str
    unit: str
    sql_statement: Optional[str] = None
    executed_at: str


class ExplainableInsights(BaseModel):
    direct_answer: str
    executive_summary: str
    verified_findings: List[Dict[str, Any]] = Field(default_factory=list)
    statistical_observations: List[str] = Field(default_factory=list)
    possible_explanations: List[str] = Field(default_factory=list)
    business_recommendations: List[str] = Field(default_factory=list)
    data_limitations: List[str] = Field(default_factory=list)
    follow_up_questions: List[str] = Field(default_factory=list)
    rejected_claims: List[str] = Field(default_factory=list)


class StageTelemetry(BaseModel):
    stage_number: int
    stage_name: str
    status: Literal["completed", "skipped", "failed", "cancelled", "needs_clarification", "denied"]
    duration_ms: float
    decision_summary: str
    step_ids: List[str] = Field(default_factory=list)
    retries: int = 0
    fallback_used: bool = False


class AuroraInvestigationState(TypedDict, total=False):
    run_id: str
    investigation_id: str
    user_question: str
    clarification_answers: Dict[str, Any]
    access_context: Dict[str, Any]
    dialect: str
    dataset_version: str
    catalog_version: str
    deadline_monotonic: float
    max_rows: int
    status: str

    # Stage 1-3
    intent: Dict[str, Any]
    schema_discovery: Dict[str, Any]
    plan: Dict[str, Any]

    # Stage 4-6
    step_sql: Dict[str, Dict[str, Any]]
    validation_verdicts: Dict[str, Dict[str, Any]]
    step_results: Dict[str, Dict[str, Any]]

    # Stage 7-9
    statistical_findings: Dict[str, Any]
    contribution_analysis: Optional[Dict[str, Any]]
    evidence_records: List[Dict[str, Any]]
    explainable_insights: Dict[str, Any]
    chart_configs: List[Dict[str, Any]]
    final_report: Dict[str, Any]

    # Telemetry & Control
    stage_telemetry: List[Dict[str, Any]]
    errors: List[str]
    warnings: List[str]
    retry_count: int
    gemini_calls: int
    cancelled: bool
    simulate_fail_step_id: Optional[str]
