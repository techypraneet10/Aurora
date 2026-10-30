from datetime import datetime
import uuid
from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from app.database.base import Base


class AnalysisSession(Base):
    """
    Tracks an autonomous research and reasoning session initiated in AURORA.
    """
    __tablename__ = "analysis_sessions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    query = Column(Text, nullable=False)
    dataset_name = Column(String(255), nullable=False, default="sample_orders.csv")
    status = Column(String(50), nullable=False, default="pending")  # pending, in_progress, completed, failed
    plan_json = Column(Text, nullable=True)
    findings_json = Column(Text, nullable=True)
    report_markdown = Column(Text, nullable=True)
    error_message = Column(Text, nullable=True)
    total_execution_time_ms = Column(Float, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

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
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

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
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
