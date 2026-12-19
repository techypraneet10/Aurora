from datetime import datetime, timezone
import uuid
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship
from app.database.base import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(String(64), primary_key=True, default=lambda: f"usr_{uuid.uuid4().hex[:12]}")
    email = Column(String(255), unique=True, nullable=False, index=True)
    full_name = Column(String(255), nullable=False)
    password_hash = Column(String(512), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    is_system_admin = Column(Boolean, default=False, nullable=False)
    email_verified = Column(Boolean, default=True, nullable=False)
    email_verified_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utc_now, onupdate=_utc_now, nullable=False)

    memberships = relationship("WorkspaceMembership", back_populates="user", cascade="all, delete-orphan")


class Workspace(Base):
    __tablename__ = "workspaces"

    id = Column(String(64), primary_key=True, default=lambda: f"ws_{uuid.uuid4().hex[:12]}")
    slug = Column(String(100), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)

    memberships = relationship("WorkspaceMembership", back_populates="workspace", cascade="all, delete-orphan")
    dataset_permissions = relationship("DatasetPermission", back_populates="workspace", cascade="all, delete-orphan")


class WorkspaceMembership(Base):
    __tablename__ = "workspace_memberships"
    __table_args__ = (UniqueConstraint("user_id", "workspace_id", name="uq_user_workspace"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    workspace_id = Column(String(64), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(String(32), nullable=False, default="viewer")  # admin | analyst | viewer
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)

    user = relationship("User", back_populates="memberships")
    workspace = relationship("Workspace", back_populates="memberships")


class DatasetPermission(Base):
    __tablename__ = "dataset_permissions"
    __table_args__ = (UniqueConstraint("workspace_id", "dataset_id", name="uq_workspace_dataset"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(String(64), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    dataset_id = Column(String(128), nullable=False, index=True)
    allowed_tables_json = Column(Text, nullable=False, default='["*"]')
    allowed_metrics_json = Column(Text, nullable=False, default='["*"]')
    can_query = Column(Boolean, default=True, nullable=False)
    can_export = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)

    workspace = relationship("Workspace", back_populates="dataset_permissions")


class UserSession(Base):
    __tablename__ = "user_sessions"

    id = Column(String(64), primary_key=True)  # JWT jti
    user_id = Column(String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    workspace_id = Column(String(64), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    revoked_at = Column(DateTime(timezone=True), nullable=True)
    revoked_reason = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)


class ValidatedPlanRecord(Base):
    __tablename__ = "validated_plans"

    validation_id = Column(String(64), primary_key=True, default=lambda: f"val_{uuid.uuid4().hex[:16]}")
    user_id = Column(String(64), nullable=False, index=True)
    workspace_id = Column(String(64), nullable=False, index=True)
    dataset_id = Column(String(128), nullable=False)
    dataset_version = Column(String(32), nullable=False)
    catalog_version = Column(String(32), nullable=False)
    plan_hash = Column(String(128), nullable=False)
    plan_json = Column(Text, nullable=False)
    budget_remaining = Column(Integer, nullable=False, default=4)
    executed_steps_json = Column(Text, nullable=False, default="[]")
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)


class SecurityAuditEvent(Base):
    __tablename__ = "security_audit_events"

    event_id = Column(String(64), primary_key=True, default=lambda: f"evt_{uuid.uuid4().hex[:16]}")
    timestamp = Column(DateTime(timezone=True), default=_utc_now, nullable=False, index=True)
    principal_id = Column(String(64), nullable=True, index=True)
    workspace_id = Column(String(64), nullable=True, index=True)
    action = Column(String(100), nullable=False, index=True)
    resource_type = Column(String(64), nullable=False)
    resource_id = Column(String(128), nullable=True)
    verdict = Column(String(16), nullable=False, index=True)  # allow | deny | error
    denial_reason = Column(String(255), nullable=True)
    run_id = Column(String(64), nullable=True)
    step_id = Column(String(32), nullable=True)
    correlation_id = Column(String(64), nullable=True)
    duration_ms = Column(Float, nullable=True)
    metadata_json = Column(Text, nullable=True)


class ExternalIdentity(Base):
    __tablename__ = "external_identities"
    __table_args__ = (UniqueConstraint("provider", "subject", name="uq_provider_subject"),)

    id = Column(String(64), primary_key=True, default=lambda: f"ext_{uuid.uuid4().hex[:12]}")
    user_id = Column(String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    provider = Column(String(32), nullable=False, index=True)  # google | apple
    issuer = Column(String(255), nullable=False)
    subject = Column(String(255), nullable=False)
    provider_email = Column(String(255), nullable=True)
    email_verified_by_provider = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)
    last_login_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)


class AuthActionToken(Base):
    __tablename__ = "auth_action_tokens"

    id = Column(String(64), primary_key=True, default=lambda: f"tok_{uuid.uuid4().hex[:12]}")
    user_id = Column(String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    purpose = Column(String(32), nullable=False, index=True)  # email_verify | password_reset
    token_hash = Column(String(128), unique=True, nullable=False, index=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    used_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)


class OAuthStateRecord(Base):
    __tablename__ = "oauth_states"

    state = Column(String(128), primary_key=True)
    provider = Column(String(32), nullable=False, index=True)
    nonce = Column(String(128), nullable=False)
    code_verifier = Column(String(128), nullable=True)
    browser_binding_hash = Column(String(128), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    consumed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)


class WorkspaceInvitation(Base):
    __tablename__ = "workspace_invitations"

    id = Column(String(64), primary_key=True, default=lambda: f"inv_{uuid.uuid4().hex[:12]}")
    workspace_id = Column(String(64), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    invited_email = Column(String(255), nullable=False, index=True)
    role = Column(String(32), nullable=False, default="analyst")
    token_hash = Column(String(128), unique=True, nullable=False, index=True)
    invited_by_user_id = Column(String(64), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    accepted_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)


class SyntheticTenantOrder(Base):
    """
    Clearly labeled synthetic tenant fixture table for PostgreSQL RLS isolation testing.
    Does not alter or misrepresent the public Olist dataset.
    """
    __tablename__ = "synthetic_tenant_orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(String(64), nullable=False, index=True)
    order_ref = Column(String(64), nullable=False)
    category = Column(String(64), nullable=False)
    revenue_amount = Column(Float, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)
