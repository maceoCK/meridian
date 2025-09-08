"""Schemas for insight endpoints."""

from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field
from app.services.analysis.models import InsightType, ConfidenceLevel


class EntityResponse(BaseModel):
    """Entity information in insight."""
    text: str
    type: str
    canonical_name: Optional[str] = None


class EvidenceResponse(BaseModel):
    """Evidence supporting an insight."""
    text: str
    source_url: str
    strength: float


class InsightResponse(BaseModel):
    """Response schema for insight information."""
    id: str
    run_id: str
    content: str
    type: InsightType
    confidence_score: float = Field(ge=0, le=1)
    confidence_level: ConfidenceLevel
    importance_score: int = Field(ge=1, le=10)
    entities: List[EntityResponse] = []
    evidence: List[EvidenceResponse] = []
    source_ids: List[str] = []
    tags: List[str] = []
    metadata: Dict[str, Any] = {}
    created_at: datetime
    
    class Config:
        from_attributes = True


class InsightListResponse(BaseModel):
    """Response for listing insights."""
    insights: List[InsightResponse]
    total: int
    page: int
    pages: int
    
    
class InsightSummaryResponse(BaseModel):
    """Summary statistics for insights."""
    total_insights: int
    by_type: Dict[str, int]
    by_confidence: Dict[str, int]
    avg_confidence: float
    avg_importance: float
    top_entities: List[Dict[str, Any]]
    
    
class InsightFilterRequest(BaseModel):
    """Request schema for filtering insights."""
    run_id: Optional[str] = Field(None, description="Filter by run ID")
    types: Optional[List[InsightType]] = Field(None, description="Filter by insight types")
    min_confidence: Optional[float] = Field(None, ge=0, le=1, description="Minimum confidence score")
    max_confidence: Optional[float] = Field(None, ge=0, le=1, description="Maximum confidence score")
    min_importance: Optional[int] = Field(None, ge=1, le=10, description="Minimum importance score")
    max_importance: Optional[int] = Field(None, ge=1, le=10, description="Maximum importance score")
    entities: Optional[List[str]] = Field(None, description="Filter by entity names")
    tags: Optional[List[str]] = Field(None, description="Filter by tags")
    search: Optional[str] = Field(None, description="Search in content")
    from_date: Optional[datetime] = Field(None, description="Filter by creation date (from)")
    to_date: Optional[datetime] = Field(None, description="Filter by creation date (to)")
    
    
class InsightGroupResponse(BaseModel):
    """Response for grouped insights."""
    group_by: str
    groups: List[Dict[str, Any]]
    total_groups: int