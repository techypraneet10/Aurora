from enum import Enum
from typing import Dict, List, Optional, Set
from pydantic import BaseModel, Field


class Permission(str, Enum):
    DATASET_LIST = "dataset:list"
    DATASET_DESCRIBE = "dataset:describe"
    METRIC_READ = "metric:read"
    INVESTIGATION_CREATE = "investigation:create"
    INVESTIGATION_READ = "investigation:read"
    INVESTIGATION_CANCEL = "investigation:cancel"
    EVIDENCE_READ = "evidence:read"
    SQL_INSPECT = "sql:inspect"
    REPORT_EXPORT = "report:export"
    WORKSPACE_MANAGE = "workspace:manage"
    AUDIT_READ = "audit:read"


ROLE_PERMISSIONS: Dict[str, Set[Permission]] = {
    "admin": {
        Permission.DATASET_LIST,
        Permission.DATASET_DESCRIBE,
        Permission.METRIC_READ,
        Permission.INVESTIGATION_CREATE,
        Permission.INVESTIGATION_READ,
        Permission.INVESTIGATION_CANCEL,
        Permission.EVIDENCE_READ,
        Permission.SQL_INSPECT,
        Permission.REPORT_EXPORT,
        Permission.WORKSPACE_MANAGE,
        Permission.AUDIT_READ,
    },
    "analyst": {
        Permission.DATASET_LIST,
        Permission.DATASET_DESCRIBE,
        Permission.METRIC_READ,
        Permission.INVESTIGATION_CREATE,
        Permission.INVESTIGATION_READ,
        Permission.INVESTIGATION_CANCEL,
        Permission.EVIDENCE_READ,
        Permission.SQL_INSPECT,
        Permission.REPORT_EXPORT,
    },
    "viewer": {
        Permission.DATASET_LIST,
        Permission.DATASET_DESCRIBE,
        Permission.METRIC_READ,
        Permission.INVESTIGATION_READ,
        Permission.EVIDENCE_READ,
    },
}


class DatasetGrant(BaseModel):
    dataset_id: str
    allowed_tables: List[str] = Field(default_factory=lambda: ["*"])
    allowed_metrics: List[str] = Field(default_factory=lambda: ["*"])
    can_query: bool = True
    can_export: bool = True


class ServerAccessContext(BaseModel):
    """
    Server-derived authorization context constructed exclusively from verified
    authentication state, active workspace membership, and dataset grants.
    Never accepted from client payloads.
    """
    user_id: str
    email: str
    full_name: str
    workspace_id: str
    workspace_slug: str
    workspace_name: str
    role: str
    permissions: List[str] = Field(default_factory=list)
    authorized_datasets: List[str] = Field(default_factory=list)
    dataset_grants: Dict[str, DatasetGrant] = Field(default_factory=dict)
    session_id: str
    policy_version: str = "3.0.0"
    is_system_admin: bool = False
    enforced_auth: bool = True

    def has_permission(self, perm: Permission | str) -> bool:
        val = perm.value if isinstance(perm, Permission) else perm
        return val in self.permissions

    def has_dataset_access(self, dataset_id: str, require_query: bool = False, require_export: bool = False) -> bool:
        grant = self.dataset_grants.get(dataset_id)
        if not grant:
            return False
        if require_query and not grant.can_query:
            return False
        if require_export and not grant.can_export:
            return False
        return True

    def to_langgraph_dict(self) -> Dict:
        return {
            "principal_id": self.user_id,
            "user_id": self.user_id,
            "workspace_id": self.workspace_id,
            "role": self.role,
            "permissions": list(self.permissions),
            "authorized_datasets": list(self.authorized_datasets),
            "session_id": self.session_id,
            "policy_version": self.policy_version,
            "environment": "governed",
            "allowed_classifications": ["public_catalog", "public_reference", "internal_analytics", "pii_pseudonymized"],
            "enforced_auth": True,
        }


def resolve_role_permissions(role: str) -> List[str]:
    perms = ROLE_PERMISSIONS.get(role.lower(), set())
    return sorted(p.value for p in perms)
