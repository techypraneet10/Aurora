from typing import List, Optional
from pydantic import BaseModel, Field


class DatasetEntry(BaseModel):
    dataset_id: str
    dataset_name: str
    dataset_version: str
    source: str
    dataset_checksum: str
    ingestion_timestamp: str
    historical_date_coverage: str
    record_count: int
    data_quality_status: str


class TableEntry(BaseModel):
    table_name: str
    business_description: str
    primary_key: List[str] = Field(default_factory=list)
    composite_keys: List[List[str]] = Field(default_factory=list)
    table_grain: str
    record_count: int
    supported_joins: List[str] = Field(default_factory=list)
    access_classification: str = "internal_analytics"
    data_quality_notes: Optional[str] = None


class ColumnEntry(BaseModel):
    table_name: str
    column_name: str
    database_type: str
    business_meaning: str
    nullable: bool
    semantic_type: str
    unit: Optional[str] = None
    sensitivity_classification: str = "internal"
    example_values: List[str] = Field(default_factory=list)


class RelationshipEntry(BaseModel):
    relationship_id: str
    source_table: str
    destination_table: str
    join_keys: List[str]
    cardinality: str
    optional: bool
    approved_join_direction: str
    allowed_join_types: List[str]
    aggregation_grain: str
    pre_aggregation_required: bool = False
    notes: str


class MetricEntry(BaseModel):
    metric_id: str
    business_name: str
    description: str
    formula: str
    postgres_formula: str
    source_tables: List[str]
    aggregation_grain: str
    approved_dimensions: List[str]
    required_filters: List[str] = Field(default_factory=list)
    allowed_join_paths: List[str] = Field(default_factory=list)
    unit: str
    version: str = "2.0.0"
    business_assumptions: str
    null_handling: str
    denominator_definition: Optional[str] = None


class GlossaryEntry(BaseModel):
    term: str
    aliases: List[str] = Field(default_factory=list)
    canonical_metric_id: Optional[str] = None
    definition: str
    distinction_note: str
    ambiguous_terms: List[str] = Field(default_factory=list)


class UnsafePatternRule(BaseModel):
    rule_id: str
    tables_involved: List[str]
    hazard_type: str
    description: str
    recommended_pattern: str


class SemanticCatalog(BaseModel):
    catalog_version: str = "2.0.0"
    generated_at: str
    dataset: DatasetEntry
    tables: List[TableEntry]
    columns: List[ColumnEntry]
    relationships: List[RelationshipEntry]
    metrics: List[MetricEntry]
    glossary: List[GlossaryEntry]
    unsafe_patterns: List[UnsafePatternRule]
