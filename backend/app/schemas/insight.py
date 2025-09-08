"""Insight-related schemas."""

from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field, validator
from uuid import UUID


class InsightType(str):
    """Insight type enumeration."""
    
    TREND = "trend"
    ANOMALY = "anomaly"
    PATTERN = "pattern"
    CORRELATION = "correlation"
    PREDICTION = "prediction"
    SUMMARY = "summary"
    RECOMMENDATION = "recommendation"


class InsightCreate(BaseModel):
    """Schema for creating an insight."""
    
    run_id: UUID = Field(..., description="Associated run ID")
    source_id: UUID = Field(..., description="Source data ID")
    prompt_id: UUID = Field(..., description="Prompt used to generate insight")
    insight_type: str = Field(..., description="Type of insight")
    title: str = Field(..., min_length=1, max_length=255, description="Insight title")
    content: str = Field(..., min_length=1, description="Insight content")
    confidence_score: float = Field(..., ge=0.0, le=1.0, description="Confidence score")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")
    entities: List[Dict[str, Any]] = Field(default_factory=list, description="Extracted entities")
    
    class Config:
        schema_extra = {
            "example": {
                "run_id": "123e4567-e89b-12d3-a456-426614174000",
                "source_id": "123e4567-e89b-12d3-a456-426614174001",
                "prompt_id": "123e4567-e89b-12d3-a456-426614174002",
                "insight_type": "trend",
                "title": "Rising Interest in AI Healthcare",
                "content": "Analysis shows 45% increase in AI healthcare mentions...",
                "confidence_score": 0.85,
                "metadata": {"category": "healthcare", "sentiment": "positive"},
                "entities": [{"name": "OpenAI", "type": "organization"}]
            }
        }


class InsightUpdate(BaseModel):
    """Schema for updating an insight."""
    
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    content: Optional[str] = Field(None, min_length=1)
    confidence_score: Optional[float] = Field(None, ge=0.0, le=1.0)
    metadata: Optional[Dict[str, Any]] = None
    is_validated: Optional[bool] = None
    validation_notes: Optional[str] = None
    
    class Config:
        schema_extra = {
            "example": {
                "confidence_score": 0.95,
                "is_validated": True,
                "validation_notes": "Manually verified against source data"
            }
        }


class InsightQuery(BaseModel):
    """Schema for querying insights with semantic search."""
    
    query: str = Field(..., min_length=1, description="Search query")
    run_ids: Optional[List[UUID]] = Field(default=None, description="Filter by run IDs")
    source_ids: Optional[List[UUID]] = Field(default=None, description="Filter by source IDs")
    insight_types: Optional[List[str]] = Field(default=None, description="Filter by insight types")
    min_confidence: Optional[float] = Field(default=0.0, ge=0.0, le=1.0, description="Minimum confidence score")
    date_from: Optional[datetime] = Field(default=None, description="Start date filter")
    date_to: Optional[datetime] = Field(default=None, description="End date filter")
    limit: int = Field(default=10, ge=1, le=100, description="Maximum results to return")
    use_semantic: bool = Field(default=True, description="Use semantic search")
    
    class Config:
        schema_extra = {
            "example": {
                "query": "healthcare AI trends",
                "insight_types": ["trend", "prediction"],
                "min_confidence": 0.7,
                "limit": 20,
                "use_semantic": True
            }
        }


class InsightResponse(BaseModel):
    """Schema for insight response."""
    
    id: UUID = Field(description="Insight ID")
    run_id: UUID = Field(description="Associated run ID")
    source_id: Optional[UUID] = Field(default=None, description="Source data ID")
    prompt_id: Optional[UUID] = Field(default=None, description="Prompt ID")
    insight_type: str = Field(description="Type of insight")
    title: str = Field(description="Insight title")
    content: str = Field(description="Insight content")
    confidence_score: float = Field(description="Confidence score")
    metadata: Dict[str, Any] = Field(description="Additional metadata")
    entities: List[Dict[str, Any]] = Field(description="Extracted entities")
    is_validated: bool = Field(default=False, description="Validation status")
    validation_notes: Optional[str] = Field(description="Validation notes")
    similarity_score: Optional[float] = Field(default=None, description="Semantic similarity score")
    created_at: datetime = Field(description="Creation timestamp")
    updated_at: datetime = Field(description="Last update timestamp")
    
    class Config:
        orm_mode = True
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            UUID: lambda v: str(v)
        }
        schema_extra = {
            "example": {
                "id": "123e4567-e89b-12d3-a456-426614174003",
                "run_id": "123e4567-e89b-12d3-a456-426614174000",
                "source_id": "123e4567-e89b-12d3-a456-426614174001",
                "prompt_id": "123e4567-e89b-12d3-a456-426614174002",
                "insight_type": "trend",
                "title": "Rising Interest in AI Healthcare",
                "content": "Analysis shows 45% increase...",
                "confidence_score": 0.85,
                "metadata": {"category": "healthcare"},
                "entities": [{"name": "OpenAI", "type": "organization"}],
                "is_validated": False,
                "similarity_score": 0.92,
                "created_at": "2024-01-01T12:00:00Z",
                "updated_at": "2024-01-01T12:00:00Z"
            }
        }


class InsightListResponse(BaseModel):
    """Response for listing insights."""
    
    items: List[InsightResponse] = Field(description="List of insights")
    total: int = Field(description="Total count")
    page: int = Field(default=1, description="Current page")
    size: int = Field(default=50, description="Page size")
    pages: int = Field(description="Total pages")
    
    class Config:
        schema_extra = {
            "example": {
                "items": [InsightResponse.Config.schema_extra["example"]],
                "total": 100,
                "page": 1,
                "size": 50,
                "pages": 2
            }
        }