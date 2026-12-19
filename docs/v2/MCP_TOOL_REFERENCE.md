# AURORA V2 — MCP Tool Reference

All four tools are registered on `aurora-v2-analytics` (`backend/app/mcp/server.py`).

## 1. `list_datasets`
- **Permission:** `dataset:list`
- **Inputs:** `search?: str`, `limit?: int = 20`
- **Outputs:** `workspace_id`, `datasets[]` (`dataset_id`, `dataset_name`, `dataset_version`, `catalog_version`, `historical_date_coverage`, `can_query`, `can_export`). Hidden datasets are omitted.

## 2. `describe_schema`
- **Permission:** `dataset:describe` + `DatasetPermission`
- **Inputs:** `dataset_id: str`, `metric_ids?: List[str]`, `tables?: List[str]`
- **Outputs:** `dataset_id`, `dataset_version`, `catalog_version`, `approved_tables[]`, `business_metrics[]`, `approved_relationships[]`, `data_limitations[]`.

## 3. `validate_plan`
- **Permission:** `investigation:create` + `DatasetPermission.can_query`
- **Inputs:** `dataset_id: str`, `plan: Dict` (typed `InvestigationPlan` with `steps[]`, `depends_on[]`, `budget`)
- **Validation:** DAG acyclicity, `max_db_steps <= 4`, Semantic Catalog metric validity, authorized table checks, and `SQLValidator` AST checks.
- **Outputs:** `validation_id`, `plan_hash` (SHA-256), `dataset_id`, `dataset_version`, `catalog_version`, `budget_remaining`, `expires_at`, `verdict`.

## 4. `execute_query`
- **Permission:** `investigation:create` + live `DatasetPermission.can_query` recheck
- **Inputs:** `validation_id: str`, `step_id: str`, `parameters?: Dict` (replacement `sql` keys forbidden)
- **Rechecks:** Principal/workspace ownership, expiration, `plan_hash` integrity, catalog/dataset versions, dependency completion, remaining budget, and `SQLValidator.validate`.
- **Outputs:** `run_id`, `step_id`, `result_id`, `columns`, `records`, `row_count`, `truncated`, `execution_time_ms`, `evidence_references[]`.
