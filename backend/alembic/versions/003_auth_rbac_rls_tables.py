"""Add Phase 3 auth, RBAC, audit, MCP plan validation, and RLS tables

Revision ID: 003_auth_rbac_rls
Revises: 002_investigation_v2
Create Date: 2026-12-17
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "003_auth_rbac_rls"
down_revision: Union[str, Sequence[str], None] = "002_investigation_v2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("password_hash", sa.String(512), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("is_system_admin", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "workspaces",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("slug", sa.String(100), nullable=False, unique=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_workspaces_slug", "workspaces", ["slug"], unique=True)

    op.create_table(
        "workspace_memberships",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.String(64), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("workspace_id", sa.String(64), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(32), nullable=False, server_default="viewer"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("user_id", "workspace_id", name="uq_user_workspace"),
    )
    op.create_index("ix_wm_user_id", "workspace_memberships", ["user_id"])
    op.create_index("ix_wm_workspace_id", "workspace_memberships", ["workspace_id"])

    op.create_table(
        "dataset_permissions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("workspace_id", sa.String(64), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("dataset_id", sa.String(128), nullable=False),
        sa.Column("allowed_tables_json", sa.Text(), nullable=False, server_default='["*"]'),
        sa.Column("allowed_metrics_json", sa.Text(), nullable=False, server_default='["*"]'),
        sa.Column("can_query", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("can_export", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("workspace_id", "dataset_id", name="uq_workspace_dataset"),
    )
    op.create_index("ix_dp_workspace_id", "dataset_permissions", ["workspace_id"])

    op.create_table(
        "user_sessions",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.String(64), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("workspace_id", sa.String(64), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_reason", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_user_sessions_user_id", "user_sessions", ["user_id"])

    op.create_table(
        "validated_plans",
        sa.Column("validation_id", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.String(64), nullable=False),
        sa.Column("workspace_id", sa.String(64), nullable=False),
        sa.Column("dataset_id", sa.String(128), nullable=False),
        sa.Column("dataset_version", sa.String(32), nullable=False),
        sa.Column("catalog_version", sa.String(32), nullable=False),
        sa.Column("plan_hash", sa.String(128), nullable=False),
        sa.Column("plan_json", sa.Text(), nullable=False),
        sa.Column("budget_remaining", sa.Integer(), nullable=False, server_default="4"),
        sa.Column("executed_steps_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_validated_plans_ws", "validated_plans", ["workspace_id"])

    op.create_table(
        "security_audit_events",
        sa.Column("event_id", sa.String(64), primary_key=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("principal_id", sa.String(64), nullable=True),
        sa.Column("workspace_id", sa.String(64), nullable=True),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("resource_type", sa.String(64), nullable=False),
        sa.Column("resource_id", sa.String(128), nullable=True),
        sa.Column("verdict", sa.String(16), nullable=False),
        sa.Column("denial_reason", sa.String(255), nullable=True),
        sa.Column("run_id", sa.String(64), nullable=True),
        sa.Column("step_id", sa.String(32), nullable=True),
        sa.Column("correlation_id", sa.String(64), nullable=True),
        sa.Column("duration_ms", sa.Float(), nullable=True),
        sa.Column("metadata_json", sa.Text(), nullable=True),
    )
    op.create_index("ix_sae_timestamp", "security_audit_events", ["timestamp"])
    op.create_index("ix_sae_workspace_id", "security_audit_events", ["workspace_id"])

    op.create_table(
        "synthetic_tenant_orders",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("workspace_id", sa.String(64), nullable=False),
        sa.Column("order_ref", sa.String(64), nullable=False),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("revenue_amount", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_sto_workspace_id", "synthetic_tenant_orders", ["workspace_id"])

    # Associate legacy V1/V2 sessions & investigation runs with restricted legacy admin workspace
    op.add_column(
        "analysis_sessions",
        sa.Column("workspace_id", sa.String(64), nullable=False, server_default="ws_legacy_admin"),
    )
    op.add_column(
        "analysis_sessions",
        sa.Column("owner_user_id", sa.String(64), nullable=False, server_default="usr_legacy_admin"),
    )
    op.create_index("ix_as_workspace_id", "analysis_sessions", ["workspace_id"])

    op.add_column(
        "investigation_runs",
        sa.Column("workspace_id", sa.String(64), nullable=False, server_default="ws_legacy_admin"),
    )
    op.add_column(
        "investigation_runs",
        sa.Column("owner_user_id", sa.String(64), nullable=False, server_default="usr_legacy_admin"),
    )
    op.create_index("ix_ir_workspace_id", "investigation_runs", ["workspace_id"])

    # Enable PostgreSQL Row-Level Security on workspace-isolated tables (fail-closed when unset)
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for tbl in ("investigation_runs", "analysis_sessions", "synthetic_tenant_orders"):
            op.execute(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY;")
            op.execute(
                f"""
                CREATE POLICY {tbl}_ws_isolation ON {tbl}
                USING (workspace_id = NULLIF(current_setting('app.current_workspace_id', true), ''))
                WITH CHECK (workspace_id = NULLIF(current_setting('app.current_workspace_id', true), ''));
                """
            )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for tbl in ("synthetic_tenant_orders", "analysis_sessions", "investigation_runs"):
            op.execute(f"DROP POLICY IF EXISTS {tbl}_ws_isolation ON {tbl};")
            op.execute(f"ALTER TABLE {tbl} DISABLE ROW LEVEL SECURITY;")

    op.drop_index("ix_ir_workspace_id", table_name="investigation_runs")
    op.drop_column("investigation_runs", "owner_user_id")
    op.drop_column("investigation_runs", "workspace_id")
    op.drop_index("ix_as_workspace_id", table_name="analysis_sessions")
    op.drop_column("analysis_sessions", "owner_user_id")
    op.drop_column("analysis_sessions", "workspace_id")
    op.drop_table("synthetic_tenant_orders")
    op.drop_table("security_audit_events")
    op.drop_table("validated_plans")
    op.drop_table("user_sessions")
    op.drop_table("dataset_permissions")
    op.drop_table("workspace_memberships")
    op.drop_table("workspaces")
    op.drop_table("users")
