from typing import Optional
from app.config import get_settings
from app.investigation.models import AccessContext, IntentClassification, SchemaDiscoveryResult
from app.semantic.catalog_service import semantic_catalog_service
from app.services.schema_service import schema_discovery_service


def discover_semantic_schema(
    intent: IntentClassification,
    question: str,
    access_context: Optional[AccessContext] = None,
    dialect: Optional[str] = None,
    pinned_dataset_version: Optional[str] = None,
    pinned_catalog_version: Optional[str] = None,
) -> SchemaDiscoveryResult:
    """
    Stage 2: Retrieves only relevant Semantic Catalog metadata for the question,
    pins dataset & catalog versions, and checks for schema drift.
    """
    target_dialect = dialect or get_settings().active_dialect
    ctx = access_context or AccessContext()
    catalog = semantic_catalog_service.get_catalog()
    ds = catalog.dataset

    if ctx.enforced_auth and ds.dataset_id not in (ctx.authorized_datasets or []):
        raise PermissionError(f"Workspace '{ctx.workspace_id}' is not authorized to access dataset '{ds.dataset_id}'.")

    if pinned_dataset_version and pinned_dataset_version != ds.dataset_version:
        raise ValueError(f"Dataset version mismatch: pinned={pinned_dataset_version}, active={ds.dataset_version}")
    if pinned_catalog_version and pinned_catalog_version != catalog.catalog_version:
        raise ValueError(f"Catalog version mismatch: pinned={pinned_catalog_version}, active={catalog.catalog_version}")

    # Determine relevant tables from resolved metrics & dimensions
    relevant_tables = {"orders"}
    approved_metrics = []
    for mid in intent.resolved_metric_ids:
        for m in catalog.metrics:
            if m.metric_id == mid:
                approved_metrics.append(m.model_dump())
                relevant_tables.update(m.source_tables)

    if "customer_state" in intent.dimensions:
        relevant_tables.update({"customers", "orders"})
    if "product_category" in intent.dimensions:
        relevant_tables.update({"order_items", "products", "product_category_name_translation"})

    if not approved_metrics and intent.intent_type not in ("unsupported_request", "non_analytics_request"):
        # Fallback to keyword-relevant context
        prompt_ctx = semantic_catalog_service.generate_relevant_context(question, dialect=target_dialect)
    else:
        prompt_ctx = semantic_catalog_service.generate_relevant_context(question, dialect=target_dialect)

    ctx = access_context or AccessContext()
    allowed_classes = set(ctx.allowed_classifications)

    table_grains = {}
    dq_notes = []
    filtered_tables = []
    for t in catalog.tables:
        if t.table_name in relevant_tables and t.access_classification in allowed_classes:
            filtered_tables.append(t.table_name)
            table_grains[t.table_name] = t.table_grain
            if t.data_quality_notes:
                dq_notes.append(f"{t.table_name}: {t.data_quality_notes}")

    approved_rels = [
        r.model_dump()
        for r in semantic_catalog_service.get_approved_join_paths(filtered_tables)
        if r.source_table in filtered_tables and r.destination_table in filtered_tables
    ]

    try:
        drift = schema_discovery_service.detect_schema_drift(dialect=target_dialect)
        drift_detected = bool(drift.get("drift_detected", False))
    except Exception:
        drift_detected = False

    return SchemaDiscoveryResult(
        dataset_id=ds.dataset_id,
        dataset_version=ds.dataset_version,
        catalog_version=catalog.catalog_version,
        dialect=target_dialect,
        historical_date_coverage=ds.historical_date_coverage,
        relevant_tables=filtered_tables,
        table_grains=table_grains,
        approved_metrics=approved_metrics,
        approved_relationships=approved_rels,
        data_quality_notes=dq_notes,
        drift_detected=drift_detected,
        prompt_context=prompt_ctx,
    )
