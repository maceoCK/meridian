"""Common dependencies for API endpoints."""

from typing import Generator, Optional, Annotated
from fastapi import Depends, HTTPException, Header, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import async_session
from app.core.config import settings
import redis.asyncio as redis
import logging

logger = logging.getLogger(__name__)


async def get_db() -> Generator[AsyncSession, None, None]:
    """Get database session."""
    async with async_session() as session:
        try:
            yield session
        finally:
            await session.close()


# Global Redis connection pool
_redis_pool = None

async def get_redis_pool() -> redis.ConnectionPool:
    """Get or create Redis connection pool."""
    global _redis_pool
    if _redis_pool is None:
        _redis_pool = redis.ConnectionPool.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True
        )
    return _redis_pool


async def get_redis() -> Generator[redis.Redis, None, None]:
    """Get Redis connection."""
    redis_client = None
    try:
        pool = await get_redis_pool()
        redis_client = redis.Redis(connection_pool=pool)
        yield redis_client
    finally:
        if redis_client:
            await redis_client.close()


async def verify_api_key(
    x_api_key: Annotated[Optional[str], Header()] = None
) -> str:
    """Verify API key from header."""
    if not settings.API_KEYS:
        # No API keys configured, allow all requests
        return "default"
    
    if not x_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key required",
            headers={"WWW-Authenticate": "ApiKey"},
        )
    
    # Check if key is valid
    if x_api_key not in settings.API_KEYS:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
            headers={"WWW-Authenticate": "ApiKey"},
        )
    
    return x_api_key


class PaginationParams:
    """Common pagination parameters."""
    
    def __init__(
        self,
        page: int = Query(1, ge=1, description="Page number"),
        limit: int = Query(20, ge=1, le=100, description="Items per page")
    ):
        self.page = page
        self.limit = limit
        self.offset = (page - 1) * limit


class FilterParams:
    """Common filter parameters for insights."""
    
    def __init__(
        self,
        run_id: Optional[str] = Query(None, description="Filter by run ID"),
        type: Optional[str] = Query(None, description="Filter by insight type"),
        min_confidence: Optional[float] = Query(None, ge=0, le=1, description="Minimum confidence score"),
        entity: Optional[str] = Query(None, description="Filter by entity"),
        source_id: Optional[str] = Query(None, description="Filter by source ID"),
    ):
        self.run_id = run_id
        self.type = type
        self.min_confidence = min_confidence
        self.entity = entity
        self.source_id = source_id


class SortParams:
    """Common sort parameters."""
    
    def __init__(
        self,
        sort: str = Query("created_at", description="Sort field"),
        order: str = Query("desc", regex="^(asc|desc)$", description="Sort order")
    ):
        self.sort = sort
        self.order = order