from datetime import datetime, timezone
import uuid
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text
from app.database.base import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class InvestigationTraceRecord(Base):
    """
    Stores privacy-safe root trace, 9-stage spans, token usage, and estimated cost
    for every V2 investigation, scoped by workspace_id.
    """
    __tablename__ = "investigation_traces"

    trace_id = Column(String(64), primary_key=True, default=lambda: f"tr_{uuid.uuid4().hex[:16]}")
    run_id = Column(String(64), nullable=False, index=True)
    investigation_id = Column(String(64), nullable=False, index=True)
    workspace_id = Column(String(64), nullable=False, index=True)
    pseudonymized_user_id = Column(String(64), nullable=False)
    dataset_version = Column(String(32), nullable=False, default="1.0.0")
    catalog_version = Column(String(32), nullable=False, default="2.0.0")
    model_id = Column(String(100), nullable=False)
    prompt_version = Column(String(64), nullable=False)
    execution_mode = Column(String(64), nullable=False, default="langgraph_v2")
    final_status = Column(String(32), nullable=False)
    total_duration_ms = Column(Float, nullable=False, default=0.0)

    # Provider-reported token usage (nullable when unavailable)
    input_tokens = Column(Integer, nullable=True)
    output_tokens = Column(Integer, nullable=True)
    cached_tokens = Column(Integer, nullable=True)
    thinking_tokens = Column(Integer, nullable=True)
    total_tokens = Column(Integer, nullable=True)
    tokens_available = Column(Boolean, nullable=False, default=False)

    model_calls = Column(Integer, nullable=False, default=0)
    retry_count = Column(Integer, nullable=False, default=0)
    fallback_used = Column(Boolean, nullable=False, default=False)
    estimated_cost_usd = Column(Float, nullable=True)
    langfuse_exported = Column(Boolean, nullable=False, default=False)
    telemetry_mode = Column(String(32), nullable=False, default="local_structured")
    spans_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False, index=True)


class BenchmarkRunRecord(Base):
    """Stores summary metrics for a reproducible benchmark evaluation run."""
    __tablename__ = "benchmark_runs"

    benchmark_run_id = Column(String(64), primary_key=True, default=lambda: f"bm_{uuid.uuid4().hex[:12]}")
    benchmark_name = Column(String(128), nullable=False)
    split = Column(String(32), nullable=False, index=True)  # development | held_out | v1_vs_v2
    dataset_checksum = Column(String(128), nullable=False)
    model_id = Column(String(100), nullable=False)
    prompt_version = Column(String(64), nullable=False)
    total_cases = Column(Integer, nullable=False)
    completed_cases = Column(Integer, nullable=False)
    failed_cases = Column(Integer, nullable=False)
    execution_accuracy = Column(Float, nullable=True)
    sql_validity_rate = Column(Float, nullable=True)
    sql_execution_rate = Column(Float, nullable=True)
    first_pass_accuracy = Column(Float, nullable=True)
    investigation_success_rate = Column(Float, nullable=True)
    evidence_coverage = Column(Float, nullable=True)
    evidence_correctness = Column(Float, nullable=True)
    p50_latency_ms = Column(Float, nullable=True)
    p95_latency_ms = Column(Float, nullable=True)
    total_tokens = Column(Integer, nullable=True)
    estimated_cost_usd = Column(Float, nullable=True)
    summary_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False, index=True)


class BenchmarkCaseResultRecord(Base):
    """Stores per-case outcome and failure taxonomy for a benchmark run."""
    __tablename__ = "benchmark_case_results"

    id = Column(Integer, primary_key=True, autoincrement=True)
    benchmark_run_id = Column(String(64), ForeignKey("benchmark_runs.benchmark_run_id", ondelete="CASCADE"), nullable=False, index=True)
    case_id = Column(String(64), nullable=False, index=True)
    split = Column(String(32), nullable=False)
    category = Column(String(32), nullable=False)
    passed = Column(Boolean, nullable=False)
    failure_category = Column(String(64), nullable=True)
    execution_time_ms = Column(Float, nullable=False, default=0.0)
    sql_valid = Column(Boolean, nullable=True)
    sql_executed = Column(Boolean, nullable=True)
    first_pass = Column(Boolean, nullable=True)
    fallback_used = Column(Boolean, nullable=False, default=False)
    retry_count = Column(Integer, nullable=False, default=0)
    input_tokens = Column(Integer, nullable=True)
    output_tokens = Column(Integer, nullable=True)
    evidence_ok = Column(Boolean, nullable=True)
    details_json = Column(Text, nullable=True)
