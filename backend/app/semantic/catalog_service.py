from typing import Any, Dict, List, Optional
from app.semantic.catalog_data import OLIST_CATALOG
from app.semantic.models import (
    GlossaryEntry,
    MetricEntry,
    RelationshipEntry,
    SemanticCatalog,
    TableEntry,
    UnsafePatternRule,
)


class SemanticCatalogService:
    """
    Provides versioned, machine-readable semantic metadata, metric resolution,
    glossary disambiguation, join-path guidance, and cardinality hazard checks.
    """

    def __init__(self, catalog: SemanticCatalog = OLIST_CATALOG):
        self._catalog = catalog

    def get_catalog(self) -> SemanticCatalog:
        return self._catalog

    def get_version(self) -> str:
        return self._catalog.catalog_version

    def list_datasets(self) -> List[Dict[str, Any]]:
        return [self._catalog.dataset.model_dump()]

    def list_tables(self) -> List[TableEntry]:
        return self._catalog.tables

    def get_table(self, table_name: str) -> Optional[TableEntry]:
        for t in self._catalog.tables:
            if t.table_name == table_name:
                return t
        return None

    def list_metrics(self) -> List[MetricEntry]:
        return self._catalog.metrics

    def search_metrics(self, query: str) -> List[MetricEntry]:
        q = (query or "").strip().lower()
        if not q:
            return self._catalog.metrics
        matches = []
        for m in self._catalog.metrics:
            haystack = f"{m.metric_id} {m.business_name} {m.description} {' '.join(m.approved_dimensions)}".lower()
            if q in haystack:
                matches.append(m)
        return matches

    def resolve_metric(self, term: str) -> Dict[str, Any]:
        t = (term or "").strip().lower()
        for g in self._catalog.glossary:
            if t == g.term.lower() or t in [a.lower() for a in g.aliases]:
                metric = next(
                    (m for m in self._catalog.metrics if m.metric_id == g.canonical_metric_id),
                    None,
                )
                return {
                    "matched_glossary_term": g.term,
                    "metric": metric.model_dump() if metric else None,
                    "distinction_note": g.distinction_note,
                    "ambiguous_terms": g.ambiguous_terms,
                }
        for m in self._catalog.metrics:
            if t == m.metric_id.lower() or t == m.business_name.lower():
                return {"matched_glossary_term": None, "metric": m.model_dump()}
        return {"matched_glossary_term": None, "metric": None, "note": "No exact metric match found."}

    def resolve_glossary(self, term: Optional[str] = None) -> List[GlossaryEntry]:
        if not term:
            return self._catalog.glossary
        q = term.strip().lower()
        return [
            g
            for g in self._catalog.glossary
            if q in g.term.lower() or any(q in a.lower() for a in g.aliases)
        ]

    def get_approved_join_paths(self, tables: Optional[List[str]] = None) -> List[RelationshipEntry]:
        if not tables:
            return self._catalog.relationships
        tset = set(tables)
        return [
            r
            for r in self._catalog.relationships
            if r.source_table in tset or r.destination_table in tset
        ]

    def detect_unsafe_patterns(
        self, tables_used: List[str], has_cte_preaggregation: bool = False
    ) -> List[UnsafePatternRule]:
        tset = set(tables_used)
        violations: List[UnsafePatternRule] = []
        for rule in self._catalog.unsafe_patterns:
            if all(t in tset for t in rule.tables_involved):
                if rule.rule_id == "CARTESIAN_ITEMS_PAYMENTS" and has_cte_preaggregation:
                    continue
                violations.append(rule)
        return violations

    def generate_relevant_context(self, question: str, dialect: str = "sqlite") -> str:
        """
        Selects only relevant tables, metrics, and relationships for a natural-language question
        so Gemini receives focused semantic guidance rather than the entire raw catalog.
        """
        q = (question or "").lower()
        selected_tables = {"orders"}

        if any(k in q for k in ["categor", "product", "item", "price", "merchandise", "freight", "seller", "revenue", "sales"]):
            selected_tables.update({"order_items", "products", "product_category_name_translation"})
        if any(k in q for k in ["seller"]):
            selected_tables.add("sellers")
        if any(k in q for k in ["payment", "gmv", "installment", "credit", "boleto", "voucher"]):
            selected_tables.add("order_payments")
        if any(k in q for k in ["review", "score", "rating", "satisfaction", "feedback"]):
            selected_tables.add("order_reviews")
        if any(k in q for k in ["state", "city", "region", "customer"]):
            selected_tables.add("customers")

        lines = [f"# Semantic Catalog Context (v{self.get_version()}, dialect={dialect})"]
        lines.append("## Relevant Tables & Grains:")
        for t in self._catalog.tables:
            if t.table_name in selected_tables:
                pk = ", ".join(t.primary_key) if t.primary_key else "None (surrogate)"
                lines.append(f"- {t.table_name} (PK: {pk}, grain: {t.table_grain}): {t.business_description}")

        lines.append("\n## Approved Relationships:")
        for r in self._catalog.relationships:
            if r.source_table in selected_tables and r.destination_table in selected_tables:
                join_pref = ", ".join(r.allowed_join_types)
                lines.append(
                    f"- {r.source_table} -> {r.destination_table} ON {', '.join(r.join_keys)} "
                    f"({r.cardinality}, allowed: {join_pref}): {r.notes}"
                )

        lines.append("\n## Relevant Business Metrics:")
        for m in self._catalog.metrics:
            if any(st in selected_tables for st in m.source_tables):
                formula = m.postgres_formula if dialect == "postgresql" else m.formula
                lines.append(f"- {m.business_name} ({m.metric_id}): {formula} [{m.unit}] — {m.business_assumptions}")

        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Phase 3: Server-Derived AccessContext Filtering
    # ------------------------------------------------------------------
    def list_authorized_datasets(self, access_ctx: Any) -> List[Dict[str, Any]]:
        ds = self._catalog.dataset
        if access_ctx is None:
            return []
        ds_id = ds.dataset_id
        if hasattr(access_ctx, "has_dataset_access"):
            if not access_ctx.has_dataset_access(ds_id):
                return []
            grant = access_ctx.dataset_grants.get(ds_id)
        else:
            auth_ds = access_ctx.get("authorized_datasets", []) if isinstance(access_ctx, dict) else []
            if ds_id not in auth_ds:
                return []
            grant = None

        item = ds.model_dump()
        item["catalog_version"] = self._catalog.catalog_version
        item["can_query"] = grant.can_query if grant else True
        item["can_export"] = grant.can_export if grant else True
        return [item]

    def get_authorized_tables(self, access_ctx: Any, dataset_id: Optional[str] = None) -> List[TableEntry]:
        ds_id = dataset_id or self._catalog.dataset.dataset_id
        if not access_ctx or ds_id != self._catalog.dataset.dataset_id:
            return []
        grant = access_ctx.dataset_grants.get(ds_id) if hasattr(access_ctx, "dataset_grants") else None
        if hasattr(access_ctx, "has_dataset_access") and not access_ctx.has_dataset_access(ds_id):
            return []
        if not grant or "*" in grant.allowed_tables:
            return self._catalog.tables
        allowed = set(grant.allowed_tables)
        return [t for t in self._catalog.tables if t.table_name in allowed]

    def get_authorized_metrics(self, access_ctx: Any, dataset_id: Optional[str] = None) -> List[MetricEntry]:
        ds_id = dataset_id or self._catalog.dataset.dataset_id
        if not access_ctx or ds_id != self._catalog.dataset.dataset_id:
            return []
        grant = access_ctx.dataset_grants.get(ds_id) if hasattr(access_ctx, "dataset_grants") else None
        if hasattr(access_ctx, "has_dataset_access") and not access_ctx.has_dataset_access(ds_id):
            return []
        if not grant or "*" in grant.allowed_metrics:
            return self._catalog.metrics
        allowed = set(grant.allowed_metrics)
        return [m for m in self._catalog.metrics if m.metric_id in allowed]

    def get_authorized_catalog(self, access_ctx: Any, dataset_id: Optional[str] = None) -> Optional[SemanticCatalog]:
        ds_id = dataset_id or self._catalog.dataset.dataset_id
        if not access_ctx or ds_id != self._catalog.dataset.dataset_id:
            return None
        if hasattr(access_ctx, "has_dataset_access") and not access_ctx.has_dataset_access(ds_id):
            return None
        tables = self.get_authorized_tables(access_ctx, ds_id)
        table_names = {t.table_name for t in tables}
        metrics = self.get_authorized_metrics(access_ctx, ds_id)
        metric_ids = {m.metric_id for m in metrics}
        relationships = [
            r for r in self._catalog.relationships
            if r.source_table in table_names and r.destination_table in table_names
        ]
        glossary = [
            g for g in self._catalog.glossary
            if not g.canonical_metric_id or g.canonical_metric_id in metric_ids
        ]
        return SemanticCatalog(
            catalog_version=self._catalog.catalog_version,
            generated_at=self._catalog.generated_at,
            dataset=self._catalog.dataset,
            tables=tables,
            columns=[c for c in self._catalog.columns if c.table_name in table_names],
            relationships=relationships,
            metrics=metrics,
            glossary=glossary,
            unsafe_patterns=self._catalog.unsafe_patterns,
        )


semantic_catalog_service = SemanticCatalogService()
