"""API v1 router aggregation."""

from fastapi import APIRouter
from .endpoints import health, runs, insights, sources

api_router = APIRouter()

# Include routers
api_router.include_router(
    health.router,
    tags=["health"],
    prefix="/health"
)

api_router.include_router(
    runs.router,
    prefix="/runs",
    tags=["runs"]
)

api_router.include_router(
    insights.router,
    prefix="/insights",
    tags=["insights"]
)

api_router.include_router(
    sources.router,
    prefix="/sources",
    tags=["sources"]
)