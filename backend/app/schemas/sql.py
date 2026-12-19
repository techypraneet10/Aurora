from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class SQLAskRequest(BaseModel):
    """Request payload for natural language to SQL generation and execution."""
    question: str = Field(
        ...,
        min_length=3,
        max_length=1000,
        description="Natural language business question to translate to SQL",
        json_schema_extra={"example": "Which are the top 10 product categories by revenue?"},
    )
    max_rows: Optional[int] = Field(
        default=500,
        ge=1,
        le=1000,
        description="Maximum number of result rows to return (clamped between 1 and 1000)",
    )


class SQLCorrectionRecord(BaseModel):
    """Details of an iterative self-correction attempt."""
    attempt: int
    sql: str
    stage: str
    error: Optional[str] = None


class SQLAskResponse(BaseModel):
    """Complete response payload for NL-to-SQL execution."""
    question: str
    sql: str
    status: str = Field(..., description="'success' or 'error'")
    columns: List[str] = Field(default_factory=list)
    records: List[Dict[str, Any]] = Field(default_factory=list)
    row_count: int = Field(default=0)
    execution_time_ms: float = Field(default=0.0)
    generation_time_ms: float = Field(default=0.0)
    total_time_ms: float = Field(default=0.0)
    attempts: int = Field(default=1)
    correction_history: List[Dict[str, Any]] = Field(default_factory=list)
    error: Optional[str] = None


class SQLValidateRequest(BaseModel):
    """Request to validate an arbitrary SQL query."""
    sql: str = Field(..., min_length=1, description="Raw SQL query string to validate")


class SQLValidateResponse(BaseModel):
    """Validation response indicating AST compliance and any security or syntax errors."""
    sql: str
    is_valid: bool
    error: Optional[str] = None
    statement_type: Optional[str] = None
    referenced_tables: List[str] = Field(default_factory=list)


class SuggestedQuestion(BaseModel):
    """Curated business analytics prompt template."""
    id: str
    category: str
    question: str
    description: str
    badge: Optional[str] = None
