"""Add Phase 4 LLMOps trace and benchmark persistence tables

Revision ID: 004_llmops_telemetry
Revises: 003_auth_rbac_rls
Create Date: 2026-12-17
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "004_llmops_telemetry"
down_revision: Union[str, Sequence[str], None] = "003_auth_rbac_rls"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "investigation_traces",
        sa.Column("trace_id", sa.String(64), primary_key=True),
        sa.Column("run_id", sa.String(64), nullable=False),
        sa.Column("investigation_id", sa.String(64), nullable=False),
        sa.Column("workspace_id", sa.String(64), nullable=False),
        sa.Column("pseudonymized_user_id", sa.String(64), nullable=False),
        sa.Column("dataset_version", sa.String(32), nullable=False, server_default="1.0.0"),
        sa.Column("catalog_version", sa.String(32), nullable=False, server_default="2.0.0"),
        sa.Column("model_id", sa.String(100), nullable=False),
        sa.Column("prompt_version", sa.String(64), nullable=False),
        sa.Column("execution_mode", sa.String(64), nullable=False, server_default="langgraph_v2"),
        sa.Column("final_status", sa.String(32), nullable=False),
        sa.Column("total_duration_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("cached_tokens", sa.Integer(), nullable=True),
        sa.Column("thinking_tokens", sa.Integer(), nullable=True),
        sa.Column("total_tokens", sa.Integer(), nullable=True),
        sa.Column("tokens_available", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("model_calls", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("fallback_used", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("estimated_cost_usd", sa.Float(), nullable=True),
        sa.Column("langfuse_exported", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("telemetry_mode", sa.String(32), nullable=False, server_default="local_structured"),
        sa.Column("spans_json", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_it_run_id", "investigation_traces", ["run_id"])
    op.create_index("ix_it_workspace_id", "investigation_traces", ["workspace_id"])

    op.create_table(
        "benchmark_runs",
        sa.Column("benchmark_run_id", sa.String(64), primary_key=True),
        sa.Column("benchmark_name", sa.String(128), nullable=False),
        sa.Column("split", sa.String(32), nullable=False),
        sa.Column("dataset_checksum", sa.String(128), nullable=False),
        sa.Column("model_id", sa.String(100), nullable=False),
        sa.Column("prompt_version", sa.String(64), nullable=False),
        sa.Column("total_cases", sa.Integer(), nullable=False),
        sa.Column("completed_cases", sa.Integer(), nullable=False),
        sa.Column("failed_cases", sa.Integer(), nullable=False),
        sa.Column("execution_accuracy", sa.Float(), nullable=True),
        sa.Column("sql_validity_rate", sa.Float(), nullable=True),
        sa.Column("sql_execution_rate", sa.Float(), nullable=True),
        sa.Column("first_pass_accuracy", sa.Float(), nullable=True),
        sa.Column("investigation_success_rate", sa.Float(), nullable=True),
        sa.Column("evidence_coverage", sa.Float(), nullable=True),
        sa.Column("evidence_correctness", sa.Float(), nullable=True),
        sa.Column("p50_latency_ms", sa.Float(), nullable=True),
        sa.Column("p95_latency_ms", sa.Float(), nullable=True),
        sa.Column("total_tokens", sa.Integer(), nullable=True),
        sa.Column("estimated_cost_usd", sa.Float(), nullable=True),
        sa.Column("summary_json", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "benchmark_case_results",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("benchmark_run_id", sa.String(64), sa.ForeignKey("benchmark_runs.benchmark_run_id", ondelete="CASCADE"), nullable=False),
        sa.Column("case_id", sa.String(64), nullable=False),
        sa.Column("split", sa.String(32), nullable=False),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("passed", sa.Boolean(), nullable=False),
        sa.Column("failure_category", sa.String(64), nullable=True),
        sa.Column("execution_time_ms", sa.Float(), nullable=False, default=0.0),
        sa.Column("sql_valid", sa.Boolean(), nullable=True),
        sa.Column("sql_executed", sa.Boolean(), nullable=True),
        sa.Column("first_pass", sa.Boolean(), nullable=True),
        sa.Column("fallback_used", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("evidence_ok", sa.Boolean(), nullable=True),
        sa.Column("details_json", sa.Text(), nullable=True),
    )
    op.create_index("ix_bcr_run", "benchmark_case_results", ["benchmark_run_id"])


def downgrade() -> None:
    op.drop_table("benchmark_case_results")
    op.drop_table("benchmark_runs")
    op.drop_table("investigation_traces")
