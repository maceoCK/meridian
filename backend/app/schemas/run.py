"""Run-related schemas."""

from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field, validator
from uuid import UUID


class RunStatus(str, Enum):
    """Run execution status."""
    
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class RunType(str, Enum):
    """Type of analysis run."""
    
    BATCH = "batch"
    STREAMING = "streaming"
    SCHEDULED = "scheduled"


class RunCreate(BaseModel):
    """Schema for creating a new run."""
    
    name: str = Field(..., min_length=1, max_length=255, description="Run name")
    description: Optional[str] = Field(default=None, description="Run description")
    run_type: RunType = Field(default=RunType.BATCH, description="Type of run")
    source_ids: List[UUID] = Field(..., min_items=1, description="List of source IDs to process")
    prompt_ids: List[UUID] = Field(..., min_items=1, description="List of prompt IDs to use")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="Run parameters")
    schedule: Optional[str] = Field(default=None, description="Cron schedule for scheduled runs")
    
    @validator("schedule")
    def validate_schedule(cls, v):
        """Validate cron schedule format."""
        if v is not None:
            # Basic validation - in production use croniter or similar
            parts = v.split()
            if len(parts) != 5:
                raise ValueError("Invalid cron format. Expected 5 fields.")
        return v
    
    class Config:
        schema_extra = {
            "example": {
                "name": "Daily Market Analysis",
                "description": "Analyze market trends from news sources",
                "run_type": "batch",
                "source_ids": ["123e4567-e89b-12d3-a456-426614174000"],
                "prompt_ids": ["123e4567-e89b-12d3-a456-426614174001"],
                "parameters": {
                    "temperature": 0.7,
                    "max_tokens": 1000
                }
            }
        }


class RunUpdate(BaseModel):
    """Schema for updating a run."""
    
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    status: Optional[RunStatus] = None
    parameters: Optional[Dict[str, Any]] = None
    schedule: Optional[str] = None
    
    class Config:
        schema_extra = {
            "example": {
                "name": "Updated Run Name",
                "status": "cancelled"
            }
        }


class RunResponse(BaseModel):
    """Schema for run response."""
    
    id: UUID = Field(description="Run ID")
    name: str = Field(description="Run name")
    description: Optional[str] = Field(description="Run description")
    run_type: RunType = Field(description="Type of run")
    status: RunStatus = Field(description="Current status")
    source_ids: List[UUID] = Field(description="Associated source IDs")
    prompt_ids: List[UUID] = Field(description="Associated prompt IDs")
    parameters: Dict[str, Any] = Field(description="Run parameters")
    schedule: Optional[str] = Field(description="Cron schedule")
    started_at: Optional[datetime] = Field(description="Start time")
    completed_at: Optional[datetime] = Field(description="Completion time")
    error_message: Optional[str] = Field(description="Error message if failed")
    insights_count: int = Field(default=0, description="Number of insights generated")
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
                "id": "123e4567-e89b-12d3-a456-426614174000",
                "name": "Daily Market Analysis",
                "description": "Analyze market trends",
                "run_type": "batch",
                "status": "completed",
                "source_ids": ["123e4567-e89b-12d3-a456-426614174001"],
                "prompt_ids": ["123e4567-e89b-12d3-a456-426614174002"],
                "parameters": {"temperature": 0.7},
                "started_at": "2024-01-01T12:00:00Z",
                "completed_at": "2024-01-01T12:30:00Z",
                "insights_count": 15,
                "created_at": "2024-01-01T11:00:00Z",
                "updated_at": "2024-01-01T12:30:00Z"
            }
        }


class RunListResponse(BaseModel):
    """Response for listing runs."""
    
    items: List[RunResponse] = Field(description="List of runs")
    total: int = Field(description="Total count")
    page: int = Field(default=1, description="Current page")
    size: int = Field(default=50, description="Page size")
    pages: int = Field(description="Total pages")
    
    class Config:
        schema_extra = {
            "example": {
                "items": [RunResponse.Config.schema_extra["example"]],
                "total": 100,
                "page": 1,
                "size": 50,
                "pages": 2
            }
        }