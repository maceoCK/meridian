"""Common dependencies for API endpoints."""

from typing import AsyncGenerator, Optional
from fastapi import Depends, HTTPException, status, Request
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import async_session
from app.core.security import verify_api_key
from app.core.config import settings


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Get async database session.
    
    Yields:
        Async database session
    """
    async with async_session() as session:
        yield session


def get_current_api_key(
    api_key: str = Depends(verify_api_key)
) -> str:
    """Get current API key from request.
    
    Args:
        api_key: Verified API key
        
    Returns:
        The API key
    """
    return api_key


def get_request_id(request: Request) -> str:
    """Get request ID from request state.
    
    Args:
        request: Current request
        
    Returns:
        Request ID
    """
    return getattr(request.state, "request_id", "unknown")


class CommonQueryParams:
    """Common query parameters for list endpoints."""
    
    def __init__(
        self,
        page: int = 1,
        size: int = 50,
        sort_by: Optional[str] = None,
        sort_desc: bool = False,
    ):
        """Initialize common query parameters.
        
        Args:
            page: Page number (1-indexed)
            size: Items per page
            sort_by: Field to sort by
            sort_desc: Sort in descending order
        """
        if page < 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Page must be >= 1"
            )
        if size < 1 or size > 100:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Size must be between 1 and 100"
            )
        
        self.page = page
        self.size = size
        self.sort_by = sort_by
        self.sort_desc = sort_desc
        self.offset = (page - 1) * size