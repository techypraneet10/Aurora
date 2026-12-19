"""Add browser_binding_hash column to oauth_states for RFC 9700 login-CSRF protection.

Revision ID: 006_oauth_browser_binding
Revises: 005_auth_gateway
Create Date: 2026-12-17
"""

from alembic import op
import sqlalchemy as sa

revision = "006_oauth_browser_binding"
down_revision = "005_auth_gateway"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("oauth_states", sa.Column("browser_binding_hash", sa.String(length=128), nullable=True))


def downgrade() -> None:
    op.drop_column("oauth_states", "browser_binding_hash")
