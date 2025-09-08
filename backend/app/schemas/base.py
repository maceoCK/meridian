"""Base response schemas."""

from typing import Optional, List, Generic, TypeVar, Any, Dict
from datetime import datetime
from pydantic import BaseModel, Field
from pydantic.generics import GenericModel


T = TypeVar('T')


class BaseResponse(BaseModel):
    """Base response model with common fields."""
    
    success: bool = Field(default=True, description="Whether the request was successful")
    message: Optional[str] = Field(default=None, description="Optional message")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Response timestamp")
    request_id: Optional[str] = Field(default=None, description="Request correlation ID")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class PaginatedResponse(GenericModel, Generic[T]):
    """Generic paginated response model."""
    
    items: List[T] = Field(description="List of items")
    total: int = Field(description="Total number of items")
    page: int = Field(default=1, description="Current page number")
    size: int = Field(default=50, description="Items per page")
    pages: int = Field(description="Total number of pages")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
    
    @classmethod
    def create(cls, items: List[T], total: int, page: int = 1, size: int = 50):
        """Create paginated response.
        
        Args:
            items: List of items for current page
            total: Total count of all items
            page: Current page number
            size: Items per page
            
        Returns:
            PaginatedResponse instance
        """
        pages = (total + size - 1) // size if size > 0 else 0
        return cls(
            items=items,
            total=total,
            page=page,
            size=size,
            pages=pages
        )


class ErrorResponse(BaseModel):
    """Error response following RFC 9457 Problem Details."""
    
    type: str = Field(description="URI reference identifying the problem type")
    title: str = Field(description="Short, human-readable summary of the problem")
    status: int = Field(description="HTTP status code")
    detail: str = Field(description="Human-readable explanation specific to this occurrence")
    instance: Optional[str] = Field(default=None, description="URI reference identifying the specific occurrence")
    errors: Optional[Dict[str, Any]] = Field(default=None, description="Additional error details")
    
    class Config:
        schema_extra = {
            "example": {
                "type": "https://httpstatuses.io/400",
                "title": "Bad Request",
                "status": 400,
                "detail": "The request body contains invalid data",
                "instance": "/api/v1/runs",
                "errors": {
                    "field": ["Field is required"]
                }
            }
        }


class HealthResponse(BaseModel):
    """Health check response."""
    
    status: str = Field(description="Service status")
    version: str = Field(description="API version")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    database: str = Field(description="Database connection status")
    vector_store: Optional[str] = Field(default=None, description="Vector store status")
    dependencies: Dict[str, str] = Field(default_factory=dict, description="External dependencies status")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
        schema_extra = {
            "example": {
                "status": "healthy",
                "version": "0.1.0",
                "timestamp": "2024-01-01T12:00:00Z",
                "database": "connected",
                "vector_store": "connected",
                "dependencies": {
                    "openai": "available",
                    "redis": "connected"
                }
            }
        }


class MessageResponse(BaseResponse):
    """Simple message response."""
    
    message: str = Field(description="Response message")
    data: Optional[Dict[str, Any]] = Field(default=None, description="Optional additional data")
    
    class Config:
        schema_extra = {
            "example": {
                "success": True,
                "message": "Operation completed successfully",
                "timestamp": "2024-01-01T12:00:00Z",
                "data": {"count": 5}
            }
        }