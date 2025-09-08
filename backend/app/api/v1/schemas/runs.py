"""Schemas for run management endpoints."""

from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field
from enum import Enum


class RunStatus(str, Enum):
    """Run status enumeration."""
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class RunStage(str, Enum):
    """Run processing stages."""
    SEARCH = "search"
    FETCH = "fetch"
    CLEAN = "clean"
    ANALYSIS = "analysis"
    AGGREGATION = "aggregation"


class RunOptions(BaseModel):
    """Options for analysis run."""
    extract_entities: bool = Field(True, description="Extract named entities")
    cluster_insights: bool = Field(True, description="Cluster similar insights")
    merge_similar: bool = Field(True, description="Merge similar insights")
    calculate_confidence: bool = Field(True, description="Calculate confidence scores")
    max_sources: int = Field(10, ge=1, le=50, description="Maximum sources to analyze")
    confidence_threshold: float = Field(0.3, ge=0, le=1, description="Minimum confidence threshold")
    similarity_threshold: float = Field(0.75, ge=0, le=1, description="Similarity threshold for clustering")


class CreateRunRequest(BaseModel):
    """Request schema for creating a new run."""
    prompt: str = Field(..., min_length=1, max_length=1000, description="Analysis prompt")
    search_query: Optional[str] = Field(None, description="Override search query")
    options: RunOptions = Field(default_factory=RunOptions, description="Run options")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Additional metadata")


class RunResponse(BaseModel):
    """Response schema for run information."""
    run_id: str
    status: RunStatus
    created_at: datetime
    updated_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    prompt: str
    search_query: Optional[str] = None
    options: RunOptions
    metadata: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    
    class Config:
        from_attributes = True


class RunStageStatus(BaseModel):
    """Status of a specific run stage."""
    stage: RunStage
    status: RunStatus
    progress: float = Field(0, ge=0, le=1)
    message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class RunStatusResponse(BaseModel):
    """Detailed run status response."""
    run_id: str
    status: RunStatus
    progress: float = Field(0, ge=0, le=1, description="Overall progress")
    stages: List[RunStageStatus]
    insights_count: int = 0
    sources_count: int = 0
    error: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class RunListResponse(BaseModel):
    """Response for listing runs."""
    runs: List[RunResponse]
    total: int
    page: int
    pages: int