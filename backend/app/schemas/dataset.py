from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class TableInfo(BaseModel):
    table_name: str
    row_count: int
    column_count: int
    columns: List[str]
    primary_key: Optional[List[str]] = None


class DatasetStatusResponse(BaseModel):
    status: str = Field(..., description="'ready' when all 9 Olist tables are loaded, 'partial' or 'uninitialized' otherwise")
    total_tables: int
    expected_tables: int = 9
    total_records: int
    database_size_mb: float
    tables: List[TableInfo]


class ColumnMetadata(BaseModel):
    name: str
    type: str
    nullable: bool
    is_primary_key: bool


class ForeignKeyRelation(BaseModel):
    column: str
    referred_table: str
    referred_column: str


class TableSchemaDetail(BaseModel):
    table_name: str
    row_count: int
    column_count: int
    columns: List[ColumnMetadata]
    foreign_keys: List[ForeignKeyRelation]
    sample_records: List[Dict[str, Any]]


class SchemaRelationship(BaseModel):
    parent_table: str
    parent_column: str
    child_table: str
    child_column: str
    type: str
    description: str


class RevenueSemanticsDetail(BaseModel):
    formula: str
    scope: str
    best_for: str


class FullSchemaResponse(BaseModel):
    tables: Dict[str, TableSchemaDetail]
    relationships: List[SchemaRelationship]
    revenue_semantics: Dict[str, Any]


class TablePreviewResponse(BaseModel):
    table_name: str
    total_rows: int
    limit: int
    offset: int
    columns: List[Dict[str, str]]
    records: List[Dict[str, Any]]


class TableIngestionReport(BaseModel):
    filename: str
    table_name: str
    status: str
    row_count: int
    column_count: int
    columns: List[str]
    total_missing_values: int
    missing_by_column: Dict[str, int]
    date_columns_parsed: List[str]
    duration_ms: float


class IngestionSummaryResponse(BaseModel):
    status: str
    total_files: int
    successful_tables: int
    total_records_loaded: int
    database_size_bytes: int
    database_size_mb: float
    total_duration_ms: float
    tables: List[TableIngestionReport]
