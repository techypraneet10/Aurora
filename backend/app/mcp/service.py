import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.investigation.models import ExecutionBudget, InvestigationPlan, PlanStep
from app.investigation.planner import validate_plan_dag
from app.models.auth import ValidatedPlanRecord
from app.security.audit_service import record_security_event
from app.security.auth_service import resolve_token_to_context
from app.security.rate_limiter import rate_limiter
from app.security.rbac import Permission, ServerAccessContext
from app.semantic.catalog_service import semantic_catalog_service
from app.services.sql_executor import sql_executor
from app.services.sql_validator import SQLValidator


class MCPAuthorizationError(Exception):
    pass


class MCPValidationError(Exception):
    pass


def _canonical_plan_hash(plan_dict: Dict[str, Any]) -> str:
    canonical = json.dumps(plan_dict, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class MCPGovernanceService:
    """
    Shared governed service layer for the 4 AURORA V2 MCP tools.
    Enforces identical authentication, RBAC, workspace isolation, catalog filtering,
    plan integrity, and SQL validation policies as FastAPI.
    """

    async def authenticate_token(self, db: AsyncSession, token: Optional[str]) -> ServerAccessContext:
        if not token:
            raise MCPAuthorizationError("Missing MCP authentication token.")
        try:
            ctx = await resolve_token_to_context(db, token)
        except Exception as exc:
            raise MCPAuthorizationError(f"MCP authentication failed: {getattr(exc, 'detail', str(exc))}")
        rate_limiter.check_and_consume(
            f"mcp:{ctx.user_id}:{ctx.workspace_id}",
            limit=get_settings().RATE_LIMIT_MCP_PER_MIN,
        )
        return ctx

    async def list_datasets(
        self,
        db: AsyncSession,
        ctx: ServerAccessContext,
        search: Optional[str] = None,
        limit: int = 20,
    ) -> Dict[str, Any]:
        if not ctx.has_permission(Permission.DATASET_LIST):
            await record_security_event(
                db,
                principal_id=ctx.user_id,
                workspace_id=ctx.workspace_id,
                action="mcp:list_datasets",
                resource_type="dataset",
                verdict="deny",
                denial_reason="missing_dataset_list_permission",
            )
            await db.commit()
            raise MCPAuthorizationError("Permission 'dataset:list' required.")

        datasets = semantic_catalog_service.list_authorized_datasets(ctx)
        if search:
            q = search.strip().lower()
            datasets = [
                d for d in datasets
                if q in d["dataset_id"].lower() or q in d["dataset_name"].lower()
            ]
        datasets = datasets[: max(1, min(limit, 50))]

        await record_security_event(
            db,
            principal_id=ctx.user_id,
            workspace_id=ctx.workspace_id,
            action="mcp:list_datasets",
            resource_type="dataset",
            verdict="allow",
            metadata={"count": len(datasets)},
        )
        await db.commit()
        return {
            "workspace_id": ctx.workspace_id,
            "datasets": [
                {
                    "dataset_id": d["dataset_id"],
                    "dataset_name": d["dataset_name"],
                    "dataset_version": d["dataset_version"],
                    "catalog_version": d["catalog_version"],
                    "historical_date_coverage": d["historical_date_coverage"],
                    "can_query": d["can_query"],
                    "can_export": d["can_export"],
                }
                for d in datasets
            ],
        }

    async def describe_schema(
        self,
        db: AsyncSession,
        ctx: ServerAccessContext,
        dataset_id: str,
        metric_ids: Optional[List[str]] = None,
        tables: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        if not ctx.has_permission(Permission.DATASET_DESCRIBE) or not ctx.has_dataset_access(dataset_id):
            await record_security_event(
                db,
                principal_id=ctx.user_id,
                workspace_id=ctx.workspace_id,
                action="mcp:describe_schema",
                resource_type="dataset",
                resource_id=dataset_id,
                verdict="deny",
                denial_reason="unauthorized_dataset_or_permission",
            )
            await db.commit()
            raise MCPAuthorizationError(f"Access denied to dataset '{dataset_id}'.")

        cat = semantic_catalog_service.get_authorized_catalog(ctx, dataset_id)
        if not cat:
            raise MCPAuthorizationError(f"Dataset '{dataset_id}' not found or unauthorized.")

        auth_tables = cat.tables
        if tables:
            tset = set(tables)
            auth_tables = [t for t in auth_tables if t.table_name in tset]

        auth_metrics = cat.metrics
        if metric_ids:
            mset = set(metric_ids)
            auth_metrics = [m for m in auth_metrics if m.metric_id in mset]

        await record_security_event(
            db,
            principal_id=ctx.user_id,
            workspace_id=ctx.workspace_id,
            action="mcp:describe_schema",
            resource_type="dataset",
            resource_id=dataset_id,
            verdict="allow",
            metadata={"tables": len(auth_tables), "metrics": len(auth_metrics)},
        )
        await db.commit()
        return {
            "dataset_id": cat.dataset.dataset_id,
            "dataset_version": cat.dataset.dataset_version,
            "catalog_version": cat.catalog_version,
            "approved_tables": [
                {
                    "table_name": t.table_name,
                    "table_grain": t.table_grain,
                    "primary_key": t.primary_key,
                    "business_description": t.business_description,
                    "columns": [c.model_dump() for c in cat.columns if c.table_name == t.table_name],
                }
                for t in auth_tables
            ],
            "business_metrics": [m.model_dump() for m in auth_metrics],
            "approved_relationships": [r.model_dump() for r in cat.relationships],
            "data_limitations": [
                "Olist timestamps cover 2016-09-04 to 2018-10-17; 2018-Q3 is truncated in Sept 2018.",
                "No COGS or profit margin data is present.",
            ],
        }

    async def validate_plan(
        self,
        db: AsyncSession,
        ctx: ServerAccessContext,
        dataset_id: str,
        plan: Dict[str, Any],
    ) -> Dict[str, Any]:
        if (
            not ctx.has_permission(Permission.INVESTIGATION_CREATE)
            or not ctx.has_dataset_access(dataset_id, require_query=True)
        ):
            await record_security_event(
                db,
                principal_id=ctx.user_id,
                workspace_id=ctx.workspace_id,
                action="mcp:validate_plan",
                resource_type="dataset",
                resource_id=dataset_id,
                verdict="deny",
                denial_reason="missing_create_or_query_permission",
            )
            await db.commit()
            raise MCPAuthorizationError(f"Not authorized to validate execution plans on '{dataset_id}'.")

        cat = semantic_catalog_service.get_authorized_catalog(ctx, dataset_id)
        if not cat:
            raise MCPAuthorizationError(f"Dataset '{dataset_id}' unauthorized.")

        try:
            steps = [PlanStep(**s) for s in plan.get("steps", [])]
            budget_raw = plan.get("budget") or {}
            budget = ExecutionBudget(**budget_raw)
            typed_plan = InvestigationPlan(
                plan_id=plan.get("plan_id") or f"mcp_plan_{uuid.uuid4().hex[:8]}",
                objective=plan.get("objective", "MCP validated investigation"),
                resolved_metrics=plan.get("resolved_metrics", []),
                time_windows=plan.get("time_windows", []),
                steps=steps,
                budget=budget,
                planner_mode="deterministic_template",
            )
            ok_dag, dag_errors = validate_plan_dag(typed_plan)
            if not ok_dag:
                raise ValueError("; ".join(dag_errors))
        except Exception as exc:
            await record_security_event(
                db,
                principal_id=ctx.user_id,
                workspace_id=ctx.workspace_id,
                action="mcp:validate_plan",
                resource_type="plan",
                resource_id=dataset_id,
                verdict="deny",
                denial_reason=str(exc)[:240],
            )
            await db.commit()
            raise MCPValidationError(f"Plan validation failed: {exc}")

        # Verify every step SQL (if provided in parameters._sql) passes SQLValidator
        allowed_table_names = {t.table_name for t in cat.tables}
        for st in typed_plan.steps:
            for req_tbl in st.required_tables:
                if req_tbl not in allowed_table_names:
                    raise MCPAuthorizationError(f"Table '{req_tbl}' is not authorized for workspace '{ctx.workspace_id}'.")
            step_sql = st.parameters.get("sql")
            if step_sql:
                ok, err, _ = SQLValidator.validate(step_sql, dialect=get_settings().active_dialect)
                if not ok:
                    raise MCPValidationError(f"Step '{st.step_id}' SQL rejected: {err}")

        plan_payload = typed_plan.model_dump()
        plan_hash = _canonical_plan_hash(plan_payload)
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=get_settings().MCP_PLAN_TTL_SECONDS)

        rec = ValidatedPlanRecord(
            validation_id=f"val_{uuid.uuid4().hex[:16]}",
            user_id=ctx.user_id,
            workspace_id=ctx.workspace_id,
            dataset_id=dataset_id,
            dataset_version=cat.dataset.dataset_version,
            catalog_version=cat.catalog_version,
            plan_hash=plan_hash,
            plan_json=json.dumps(plan_payload),
            budget_remaining=typed_plan.budget.max_db_steps,
            executed_steps_json="[]",
            expires_at=expires_at,
        )
        db.add(rec)
        await record_security_event(
            db,
            principal_id=ctx.user_id,
            workspace_id=ctx.workspace_id,
            action="mcp:validate_plan",
            resource_type="validated_plan",
            resource_id=rec.validation_id,
            verdict="allow",
            metadata={"dataset_id": dataset_id, "steps": len(typed_plan.steps)},
        )
        await db.commit()
        return {
            "validation_id": rec.validation_id,
            "plan_hash": plan_hash,
            "dataset_id": dataset_id,
            "dataset_version": rec.dataset_version,
            "catalog_version": rec.catalog_version,
            "budget_remaining": rec.budget_remaining,
            "expires_at": expires_at.isoformat(),
            "verdict": "valid",
        }

    async def execute_query(
        self,
        db: AsyncSession,
        ctx: ServerAccessContext,
        validation_id: str,
        step_id: str,
        parameters: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        # Recheck live permissions
        if not ctx.has_permission(Permission.INVESTIGATION_CREATE):
            raise MCPAuthorizationError("Permission 'investigation:create' required.")

        res = await db.execute(select(ValidatedPlanRecord).where(ValidatedPlanRecord.validation_id == validation_id))
        rec = res.scalar_one_or_none()
        if not rec:
            raise MCPAuthorizationError("Validation record not found.")

        if rec.user_id != ctx.user_id or rec.workspace_id != ctx.workspace_id:
            await record_security_event(
                db,
                principal_id=ctx.user_id,
                workspace_id=ctx.workspace_id,
                action="mcp:execute_query",
                resource_type="validated_plan",
                resource_id=validation_id,
                step_id=step_id,
                verdict="deny",
                denial_reason="cross_principal_or_workspace_plan_access",
            )
            await db.commit()
            raise MCPAuthorizationError("Validated plan belongs to another user or workspace.")

        if not ctx.has_dataset_access(rec.dataset_id, require_query=True):
            await record_security_event(
                db,
                principal_id=ctx.user_id,
                workspace_id=ctx.workspace_id,
                action="mcp:execute_query",
                resource_type="validated_plan",
                resource_id=validation_id,
                step_id=step_id,
                verdict="deny",
                denial_reason="dataset_permission_revoked",
            )
            await db.commit()
            raise MCPAuthorizationError("Dataset query permission has been revoked.")

        now = datetime.now(timezone.utc)
        exp = rec.expires_at.replace(tzinfo=timezone.utc) if rec.expires_at.tzinfo is None else rec.expires_at
        if exp <= now:
            await record_security_event(
                db,
                principal_id=ctx.user_id,
                workspace_id=ctx.workspace_id,
                action="mcp:execute_query",
                resource_type="validated_plan",
                resource_id=validation_id,
                step_id=step_id,
                verdict="deny",
                denial_reason="validation_expired",
            )
            await db.commit()
            raise MCPAuthorizationError("Validation identifier has expired.")

        plan_dict = json.loads(rec.plan_json)
        if _canonical_plan_hash(plan_dict) != rec.plan_hash:
            raise MCPValidationError("Plan integrity check failed: plan payload tampered.")

        cat = semantic_catalog_service.get_authorized_catalog(ctx, rec.dataset_id)
        if not cat or cat.dataset.dataset_version != rec.dataset_version or cat.catalog_version != rec.catalog_version:
            raise MCPValidationError("Dataset or catalog version mismatch since plan validation.")

        if rec.budget_remaining <= 0:
            raise MCPValidationError("Execution budget exhausted for this validated plan.")

        step = next((s for s in plan_dict.get("steps", []) if s["step_id"] == step_id), None)
        if not step:
            raise MCPValidationError(f"Step '{step_id}' not found in validated plan.")

        executed_steps = set(json.loads(rec.executed_steps_json or "[]"))
        if step_id in executed_steps:
            raise MCPValidationError(f"Duplicate execution rejected: step '{step_id}' already executed.")
        for dep in step.get("depends_on", []):
            if dep not in executed_steps:
                raise MCPValidationError(f"Upstream dependency '{dep}' has not completed yet.")

        # Never accept arbitrary replacement SQL in parameters
        if parameters and any(k.lower() in ("sql", "_sql", "query") for k in parameters.keys()):
            raise MCPAuthorizationError("Replacement SQL in execute_query parameters is forbidden.")

        step_sql = (step.get("parameters") or {}).get("sql")
        if not step_sql:
            raise MCPValidationError(f"Step '{step_id}' has no validated SQL template.")

        dialect = get_settings().active_dialect
        ok, err, _ = SQLValidator.validate(step_sql, dialect=dialect)
        if not ok:
            raise MCPValidationError(f"Re-validation failed: {err}")

        merged_params = {k: v for k, v in (step.get("parameters") or {}).items() if k != "sql"}
        if parameters:
            merged_params.update(parameters)

        exec_res = sql_executor.execute_query(
            step_sql,
            params=merged_params or None,
            max_rows=min(plan_dict.get("budget", {}).get("max_rows_per_step", 500), 500),
            dialect=dialect,
        )
        if exec_res["status"] != "success":
            raise MCPValidationError(f"Query execution error: {exec_res.get('error')}")

        executed_steps.add(step_id)
        rec.executed_steps_json = json.dumps(sorted(executed_steps))
        rec.budget_remaining = max(0, rec.budget_remaining - 1)

        run_id = f"mcp_run_{validation_id[-8:]}"
        result_id = f"res_{uuid.uuid4().hex[:8]}"
        await record_security_event(
            db,
            principal_id=ctx.user_id,
            workspace_id=ctx.workspace_id,
            action="mcp:execute_query",
            resource_type="validated_plan",
            resource_id=validation_id,
            run_id=run_id,
            step_id=step_id,
            verdict="allow",
            duration_ms=exec_res.get("execution_time_ms"),
            metadata={"row_count": exec_res.get("row_count", 0)},
        )
        await db.commit()

        return {
            "run_id": run_id,
            "step_id": step_id,
            "result_id": result_id,
            "columns": exec_res["columns"],
            "records": exec_res["records"],
            "row_count": exec_res["row_count"],
            "truncated": exec_res.get("truncated", False),
            "execution_time_ms": exec_res["execution_time_ms"],
            "evidence_references": [
                {
                    "run_id": run_id,
                    "step_id": step_id,
                    "result_id": result_id,
                    "dataset_id": rec.dataset_id,
                    "dataset_version": rec.dataset_version,
                    "catalog_version": rec.catalog_version,
                    "metric_ids": step.get("metric_ids", []),
                }
            ],
        }


mcp_governance_service = MCPGovernanceService()
