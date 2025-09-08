"""Main API router for v1 endpoints."""

from fastapi import APIRouter

from .endpoints import runs, insights, sources, auth, websocket, export

api_router = APIRouter()

# Authentication endpoints
api_router.include_router(
    auth.router,
    prefix="/auth",
    tags=["authentication"]
)

# Include all endpoint routers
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

# Export endpoints
api_router.include_router(
    export.router,
    prefix="/export",
    tags=["export"]
)

# WebSocket endpoints (no prefix as it includes /ws in the route)
api_router.include_router(
    websocket.router,
    tags=["websocket"]
)