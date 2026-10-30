from datetime import datetime
from typing import Dict, Any, Optional
from pydantic import BaseModel, Field


class GeminiConfigStatus(BaseModel):
    configured: bool = Field(..., description="Whether a valid GEMINI_API_KEY is detected in backend environment")
    model: str = Field(..., description="Configured Gemini model")
    status_message: str = Field(..., description="Human-readable status of Gemini integration")


class DatabaseStatus(BaseModel):
    connected: bool = Field(..., description="Database connectivity test result")
    dialect: str = Field(..., description="Database driver dialect (e.g., sqlite+aiosqlite)")
    error: Optional[str] = Field(default=None, description="Connection error message if degraded")


class DatasetStatus(BaseModel):
    available: bool = Field(..., description="Whether Olist data directory and sample dataset exist")
    data_dir: str = Field(..., description="Configured Olist data directory path")
    sample_orders_found: bool = Field(..., description="Whether sample_orders.csv is present")
    record_count: int = Field(default=0, description="Number of sample records loaded")


class HealthResponse(BaseModel):
    status: str = Field(..., description="'healthy' if core services pass, 'degraded' if optional items require attention")
    project: str = Field(default="AURORA")
    version: str = Field(default="0.1.0")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    environment: str = Field(..., description="Runtime environment")
    database: DatabaseStatus
    gemini: GeminiConfigStatus
    dataset: DatasetStatus
    system: Dict[str, Any] = Field(default_factory=dict, description="OS, Python, and runtime diagnostics")
