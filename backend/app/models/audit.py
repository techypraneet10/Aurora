from datetime import datetime, timezone
import uuid
from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from app.database.base import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AnalysisSession(Base):
    """
    Tracks an autonomous research and reasoning session initiated in AURORA.
    """
    __tablename__ = "analysis_sessions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    workspace_id = Column(String(64), nullable=False, default="ws_legacy_admin", index=True)
    owner_user_id = Column(String(64), nullable=False, default="usr_legacy_admin", index=True)
    query = Column(Text, nullable=False)
    dataset_name = Column(String(255), nullable=False, default="sample_orders.csv")
    status = Column(String(50), nullable=False, default="pending")  # pending, in_progress, completed, failed
    plan_json = Column(Text, nullable=True)
    findings_json = Column(Text, nullable=True)
    report_markdown = Column(Text, nullable=True)
    error_message = Column(Text, nullable=True)
    total_execution_time_ms = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utc_now, onupdate=_utc_now, nullable=False)

    traces = relationship("AgentExecutionTrace", back_populates="session", cascade="all, delete-orphan")


class AgentExecutionTrace(Base):
    """
    Records granular step-by-step reasoning, observations, and tool executions from LangGraph nodes.
    """
    __tablename__ = "agent_execution_traces"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String(36), ForeignKey("analysis_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    step_number = Column(Integer, nullable=False)
    agent_role = Column(String(50), nullable=False)  # planner, analyst, reporter
    thought_process = Column(Text, nullable=True)
    action_taken = Column(String(255), nullable=True)
    observation_data = Column(Text, nullable=True)
    execution_time_ms = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)

    session = relationship("AnalysisSession", back_populates="traces")


class DatasetRegistry(Base):
    """
    Tracks registered business intelligence datasets available in the environment.
    """
    __tablename__ = "dataset_registry"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), unique=True, nullable=False, index=True)
    file_path = Column(String(500), nullable=False)
    row_count = Column(Integer, default=0)
    column_count = Column(Integer, default=0)
    summary_metadata = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)


class InvestigationRun(Base):
    """
    Persists V2 multi-step investigation runs, lifecycle state, plan, and final report.
    """
    __tablename__ = "investigation_runs"

    id = Column(String(64), primary_key=True)
    workspace_id = Column(String(64), nullable=False, default="ws_legacy_admin", index=True)
    owner_user_id = Column(String(64), nullable=False, default="usr_legacy_admin", index=True)
    question = Column(Text, nullable=False)
    status = Column(String(32), nullable=False, default="accepted", index=True)
    execution_completeness = Column(String(32), nullable=True)
    dialect = Column(String(32), nullable=False, default="postgresql")
    dataset_version = Column(String(32), nullable=False, default="1.0.0")
    catalog_version = Column(String(32), nullable=False, default="2.0.0")
    intent_json = Column(Text, nullable=True)
    plan_json = Column(Text, nullable=True)
    report_json = Column(Text, nullable=True)
    total_duration_ms = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utc_now, onupdate=_utc_now, nullable=False)


class InvestigationStepRecord(Base):
    """
    Persists individual DAG step SQL, validation verdict, and serialized result snapshot.
    """
    __tablename__ = "investigation_steps"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(64), ForeignKey("investigation_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    step_id = Column(String(32), nullable=False)
    result_id = Column(String(64), nullable=False)
    status = Column(String(32), nullable=False)
    sql_text = Column(Text, nullable=True)
    sql_source = Column(String(32), nullable=True)
    row_count = Column(Integer, default=0)
    execution_time_ms = Column(Float, default=0.0)
    result_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)


class InvestigationEvidenceRecord(Base):
    """
    Persists evidence provenance links for every material numerical claim.
    """
    __tablename__ = "investigation_evidence"

    id = Column(Integer, primary_key=True, autoincrement=True)
    evidence_id = Column(String(64), nullable=False)
    run_id = Column(String(64), ForeignKey("investigation_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    step_id = Column(String(32), nullable=False)
    result_id = Column(String(64), nullable=False)
    metric_id = Column(String(100), nullable=False)
    metric_version = Column(String(32), nullable=False)
    dataset_version = Column(String(32), nullable=False)
    catalog_version = Column(String(32), nullable=False)
    source_cell = Column(String(255), nullable=False)
    evidence_json = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)
