"""Add Phase 2 investigation persistence tables

Revision ID: 002_investigation_v2
Revises: 001_initial_v2
Create Date: 2026-12-17
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "002_investigation_v2"
down_revision: Union[str, Sequence[str], None] = "001_initial_v2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "investigation_runs",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="accepted"),
        sa.Column("execution_completeness", sa.String(32), nullable=True),
        sa.Column("dialect", sa.String(32), nullable=False, server_default="postgresql"),
        sa.Column("dataset_version", sa.String(32), nullable=False, server_default="1.0.0"),
        sa.Column("catalog_version", sa.String(32), nullable=False, server_default="2.0.0"),
        sa.Column("intent_json", sa.Text(), nullable=True),
        sa.Column("plan_json", sa.Text(), nullable=True),
        sa.Column("report_json", sa.Text(), nullable=True),
        sa.Column("total_duration_ms", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_investigation_runs_status", "investigation_runs", ["status"])

    op.create_table(
        "investigation_steps",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("run_id", sa.String(64), sa.ForeignKey("investigation_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("step_id", sa.String(32), nullable=False),
        sa.Column("result_id", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("sql_text", sa.Text(), nullable=True),
        sa.Column("sql_source", sa.String(32), nullable=True),
        sa.Column("row_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("execution_time_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("result_json", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_investigation_steps_run_id", "investigation_steps", ["run_id"])

    op.create_table(
        "investigation_evidence",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("evidence_id", sa.String(64), nullable=False),
        sa.Column("run_id", sa.String(64), sa.ForeignKey("investigation_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("step_id", sa.String(32), nullable=False),
        sa.Column("result_id", sa.String(64), nullable=False),
        sa.Column("metric_id", sa.String(100), nullable=False),
        sa.Column("metric_version", sa.String(32), nullable=False),
        sa.Column("dataset_version", sa.String(32), nullable=False),
        sa.Column("catalog_version", sa.String(32), nullable=False),
        sa.Column("source_cell", sa.String(255), nullable=False),
        sa.Column("evidence_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_investigation_evidence_run_id", "investigation_evidence", ["run_id"])


def downgrade() -> None:
    op.drop_table("investigation_evidence")
    op.drop_table("investigation_steps")
    op.drop_table("investigation_runs")
