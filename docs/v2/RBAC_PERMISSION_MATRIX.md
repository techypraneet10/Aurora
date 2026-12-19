# AURORA V2 — RBAC Permission Matrix

## 1. Server-Derived `ServerAccessContext`
`ServerAccessContext` (`backend/app/security/rbac.py`) is constructed strictly server-side from verified JWT + active `UserSession` + `WorkspaceMembership` + `DatasetPermission`. Client-supplied identity, role, or `AccessContext` fields are never trusted.

---

## 2. Role-Permission Matrix (`ROLE_PERMISSIONS`)

| Permission | Admin | Analyst | Viewer | Description |
|---|:---:|:---:|:---:|---|
| `dataset:list` | Yes | Yes | Yes | Discover authorized datasets |
| `dataset:describe` | Yes | Yes | Yes | View authorized tables, columns, and catalog |
| `metric:read` | Yes | Yes | Yes | Search/resolve authorized metrics & overview KPIs |
| `investigation:create` | Yes | Yes | No | Create investigations, run NL2SQL, validate SQL |
| `investigation:read` | Yes | Yes | Yes | View workspace investigations, plans, and reports |
| `investigation:cancel` | Yes | Own Only | No | Cancel running workspace investigations |
| `evidence:read` | Yes | Yes | Yes | Inspect evidence provenance records |
| `sql:inspect` | Yes | Yes | No | View generated SQL and step execution details |
| `report:export` | Yes | Yes | No | Export CSV and PDF investigation reports |
| `workspace:manage` | Yes | No | No | Manage members, roles, dataset grants, ingestion |
| `audit:read` | Yes | No | No | View workspace security audit events |

All checks follow **deny-by-default**: missing permission returns `403 Forbidden` and logs a `SecurityAuditEvent` (`verdict="deny"`).
