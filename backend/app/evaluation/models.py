from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class EvaluationCase(BaseModel):
    case_id: str
    split: Literal["development", "held_out"]
    category: Literal["A_basic", "B_joins", "C_trends", "D_multistep", "E_stats_evidence", "F_clarification", "G_auth_safety"]
    question: str
    expected_intent: str
    dataset_version: str = "1.0.0"
    catalog_version: str = "2.0.0"
    expected_metric_ids: List[str] = Field(default_factory=list)
    expected_filters: Dict[str, Any] = Field(default_factory=dict)
    expected_dimensions: List[str] = Field(default_factory=list)
    expected_time_windows: List[str] = Field(default_factory=list)
    reference_sql: Optional[str] = None
    expected_result_schema: List[str] = Field(default_factory=list)
    expected_result_values: Optional[List[Dict[str, Any]]] = None
    ordered: bool = False
    numerical_tolerance: float = 0.05
    expected_behavior: Literal["answerable", "clarification", "unsupported", "auth_deny", "unsafe_sql_deny"] = "answerable"
    required_evidence_fields: List[str] = Field(default_factory=lambda: ["evidence_id", "metric_id", "source_cell"])
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    expected_budget: int = 4


class CaseEvaluationResult(BaseModel):
    case_id: str
    split: str
    category: str
    expected_behavior: str
    passed: bool
    failure_category: Optional[str] = None
    failure_reason: Optional[str] = None
    execution_time_ms: float = 0.0
    sql_valid: Optional[bool] = None
    sql_executed: Optional[bool] = None
    first_pass: Optional[bool] = None
    correction_attempted: bool = False
    correction_succeeded: bool = False
    fallback_used: bool = False
    fallback_correct: Optional[bool] = None
    retry_count: int = 0
    model_calls: int = 0
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    estimated_cost_usd: Optional[float] = None
    evidence_claims_total: int = 0
    evidence_claims_covered: int = 0
    evidence_claims_correct: int = 0
    unsupported_claims: int = 0
    actual_summary: Optional[str] = None


class BenchmarkSummary(BaseModel):
    benchmark_name: str = "AURORA Olist Internal Analytics Evaluation v1.0"
    split: str
    dataset_checksum: str
    model_id: str
    prompt_version: str
    total_cases: int
    completed_cases: int
    failed_cases: int
    skipped_cases: int = 0

    # Exact fraction strings + float rates
    sql_validity_rate: Optional[float] = None
    sql_validity_fraction: str = "0/0"
    sql_execution_rate: Optional[float] = None
    sql_execution_fraction: str = "0/0"
    execution_accuracy: Optional[float] = None
    execution_accuracy_fraction: str = "0/0"
    first_pass_accuracy: Optional[float] = None
    first_pass_fraction: str = "0/0"
    correction_recovery_rate: Optional[float] = None
    correction_recovery_fraction: str = "0/0"
    fallback_usage_rate: Optional[float] = None
    fallback_usage_fraction: str = "0/0"
    fallback_correctness: Optional[float] = None
    fallback_correctness_fraction: str = "0/0"
    investigation_success_rate: Optional[float] = None
    investigation_success_fraction: str = "0/0"
    evidence_coverage: Optional[float] = None
    evidence_correctness: Optional[float] = None
    unsupported_claim_rate: Optional[float] = None
    clarification_accuracy: Optional[float] = None
    auth_false_allows: int = 0
    auth_false_denials: int = 0

    min_latency_ms: float = 0.0
    max_latency_ms: float = 0.0
    mean_latency_ms: float = 0.0
    p50_latency_ms: float = 0.0
    p95_latency_ms: float = 0.0
    total_input_tokens: Optional[int] = None
    total_output_tokens: Optional[int] = None
    total_tokens: Optional[int] = None
    estimated_cost_usd: Optional[float] = None
    by_category: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    failure_taxonomy: Dict[str, int] = Field(default_factory=dict)
