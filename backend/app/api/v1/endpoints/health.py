"""Health check endpoints."""

import logging
import os
from typing import Dict, Any
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.api.deps import get_db
from app.api.v1.dependencies import get_redis
import redis.asyncio as redis
import httpx
import asyncio
from app.schemas.base import HealthResponse
from app.core.config import settings

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get(
    "/",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Health Check",
    description="Check the health status of the API and its dependencies"
)
async def health_check(
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(get_redis)
) -> HealthResponse:
    """Perform health check on the API and its dependencies.
    
    Args:
        db: Database session
        
    Returns:
        Health status response
    """
    health_status = {
        "status": "healthy",
        "version": settings.VERSION,
        "database": "unknown",
        "vector_store": None,
        "dependencies": {}
    }
    
    # Check database connection
    try:
        result = await db.execute(text("SELECT 1"))
        result.scalar()
        health_status["database"] = "connected"
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        health_status["database"] = "disconnected"
        health_status["status"] = "degraded"
    
    # Check vector store (ChromaDB)
    try:
        # Check if ChromaDB directory exists
        import os
        chroma_dir = settings.CHROMA_PERSIST_DIR
        if os.path.exists(chroma_dir):
            health_status["vector_store"] = "available"
        else:
            health_status["vector_store"] = "not_initialized"
    except Exception as e:
        logger.warning(f"Vector store health check failed: {e}")
        health_status["vector_store"] = "error"
    
    # Check external dependencies
    dependencies: Dict[str, str] = {}
    
    # Check LLM API availability (OpenRouter)
    openrouter_key = os.getenv("OPENROUTER_API_KEY")
    if openrouter_key:
        try:
            # Quick check with timeout
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    "https://openrouter.ai/api/v1/models",
                    headers={"Authorization": f"Bearer {openrouter_key}"},
                    timeout=2.0
                )
                if response.status_code == 200:
                    dependencies["llm_api"] = "available"
                else:
                    dependencies["llm_api"] = "auth_failed"
        except asyncio.TimeoutError:
            dependencies["llm_api"] = "timeout"
        except Exception as e:
            logger.warning(f"LLM API check failed: {e}")
            dependencies["llm_api"] = "unavailable"
    
    # Check Redis if configured
    if redis_client:
        try:
            # Ping Redis
            await redis_client.ping()
            dependencies["redis"] = "connected"
        except Exception as e:
            logger.warning(f"Redis health check failed: {e}")
            dependencies["redis"] = "disconnected"
    
    # Check Tavily API (search service)
    tavily_key = os.getenv("TAVILY_API_KEY")
    if tavily_key:
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    "https://api.tavily.com/search",
                    json={"api_key": tavily_key, "query": "test", "max_results": 1},
                    timeout=2.0
                )
                if response.status_code in [200, 400]:  # 400 means API works but may have usage limits
                    dependencies["search_api"] = "available"
                else:
                    dependencies["search_api"] = "unavailable"
        except Exception as e:
            logger.warning(f"Tavily API check failed: {e}")
            dependencies["search_api"] = "unavailable"
    
    health_status["dependencies"] = dependencies
    
    # Determine overall status
    if health_status["database"] == "disconnected":
        health_status["status"] = "unhealthy"
    elif any(v == "disconnected" or v == "unavailable" for v in dependencies.values()):
        health_status["status"] = "degraded"
    
    return HealthResponse(**health_status)


@router.get(
    "/ready",
    status_code=status.HTTP_200_OK,
    summary="Readiness Check",
    description="Check if the service is ready to accept requests"
)
async def readiness_check(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    """Check if service is ready to accept requests.
    
    Args:
        db: Database session
        
    Returns:
        Readiness status
        
    Raises:
        HTTPException: If service is not ready
    """
    # Check critical dependencies
    try:
        result = await db.execute(text("SELECT 1"))
        result.scalar()
    except Exception as e:
        logger.error(f"Readiness check failed: {e}")
        return {"ready": False, "reason": "Database not available"}
    
    return {"ready": True}


@router.get(
    "/live",
    status_code=status.HTTP_200_OK,
    summary="Liveness Check",
    description="Check if the service is alive"
)
async def liveness_check() -> Dict[str, Any]:
    """Simple liveness check.
    
    Returns:
        Liveness status
    """
    return {"alive": True}