"""Main FastAPI application entry point."""

import logging
import sys
from contextlib import asynccontextmanager
from typing import Any, Dict

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1.api import api_router
from app.core.config import settings
from app.middleware.cors import setup_cors
from app.middleware.logging import LoggingMiddleware

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s' if settings.LOG_FORMAT == "text" else None,
    handlers=[logging.StreamHandler(sys.stdout)]
)

if settings.LOG_FORMAT == "json":
    import json
    
    class JSONFormatter(logging.Formatter):
        def format(self, record):
            log_obj = {
                "timestamp": self.formatTime(record),
                "level": record.levelname,
                "logger": record.name,
                "message": record.getMessage(),
            }
            if hasattr(record, "request_id"):
                log_obj["request_id"] = record.request_id
            if record.exc_info:
                log_obj["exception"] = self.formatException(record.exc_info)
            return json.dumps(log_obj)
    
    for handler in logging.root.handlers:
        handler.setFormatter(JSONFormatter())

logger = logging.getLogger(__name__)

# Silence ChromaDB telemetry errors
logging.getLogger("chromadb.telemetry.product.posthog").setLevel(logging.CRITICAL)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager.
    
    Args:
        app: FastAPI application instance
    """
    # Startup
    logger.info(f"Starting {settings.PROJECT_NAME} v{settings.VERSION}")
    logger.info(f"Debug mode: {settings.DEBUG}")
    logger.info(f"CORS origins: {settings.BACKEND_CORS_ORIGINS}")
    
    # Initialize database connection pool
    try:
        from app.db.session import engine
        from app.db.base import Base
        
        logger.info("Initializing database...")
        async with engine.begin() as conn:
            # Create tables if they don't exist
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Database initialized")
        app.state.db_connected = True
    except Exception as e:
        logger.warning(f"Database initialization failed: {e}")
        logger.warning("Running without database connection")
        app.state.db_connected = False
    
    # Initialize vector store
    try:
        if settings.CHROMA_PERSIST_DIR:
            logger.info(f"Initializing ChromaDB at {settings.CHROMA_PERSIST_DIR}")
            import chromadb
            from chromadb.config import Settings as ChromaSettings
            
            # Ensure directory exists
            settings.CHROMA_PERSIST_DIR.mkdir(parents=True, exist_ok=True)
            
            # Initialize ChromaDB client with telemetry disabled
            chroma_settings = ChromaSettings(
                anonymized_telemetry=False,
                allow_reset=True,
                is_persistent=True
            )
            
            # Set environment variable to ensure telemetry is disabled
            import os
            os.environ["ANONYMIZED_TELEMETRY"] = "False"
            
            app.state.chroma_client = chromadb.PersistentClient(
                path=str(settings.CHROMA_PERSIST_DIR),
                settings=chroma_settings
            )
            
            # Get or create collection
            app.state.chroma_collection = app.state.chroma_client.get_or_create_collection(
                name=settings.CHROMA_COLLECTION_NAME,
                metadata={"hnsw:space": "cosine"}
            )
            logger.info("ChromaDB initialized")
            app.state.chroma_initialized = True
    except Exception as e:
        logger.warning(f"ChromaDB initialization failed: {e}")
        app.state.chroma_initialized = False
    
    # Initialize Redis cache
    try:
        if settings.REDIS_URL:
            logger.info(f"Initializing Redis connection to {settings.REDIS_URL}")
            import redis.asyncio as redis
            app.state.redis = await redis.from_url(
                settings.REDIS_URL,
                encoding="utf-8",
                decode_responses=True
            )
            # Test connection
            await app.state.redis.ping()
            logger.info("Redis initialized")
            app.state.redis_connected = True
    except Exception as e:
        logger.warning(f"Redis initialization failed: {e}")
        app.state.redis = None
        app.state.redis_connected = False
    
    yield
    
    # Shutdown
    logger.info("Shutting down application")
    
    # Cleanup resources
    if getattr(app.state, "db_connected", False):
        logger.info("Closing database connections...")
        try:
            from app.db.session import engine
            await engine.dispose()
        except Exception as e:
            logger.warning(f"Error closing database: {e}")
    
    # Close Redis connections
    if hasattr(app.state, "redis") and app.state.redis:
        logger.info("Closing Redis connection...")
        try:
            await app.state.redis.close()
        except Exception as e:
            logger.warning(f"Error closing Redis: {e}")
    
    # ChromaDB client doesn't need explicit cleanup
    logger.info("Cleanup complete")


# Create FastAPI application
app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
    debug=settings.DEBUG,
    description="""
    ## Meridian AI Agent System API
    
    This API provides endpoints for managing AI agent runs, querying insights, and handling source data.
    
    ### Features
    - 🤖 **AI Agent Orchestration**: Create and manage analysis runs with multiple agents
    - 🔍 **Semantic Search**: Query insights using natural language
    - 📊 **Source Management**: Upload and process various document formats
    - 🔐 **API Key Authentication**: Secure access with API keys
    - 📝 **Comprehensive Logging**: Request/response logging with correlation IDs
    
    ### Authentication
    All endpoints (except health checks) require an API key in the `X-API-Key` header.
    
    """,
    responses={
        401: {
            "description": "Unauthorized - Invalid or missing API key",
            "content": {
                "application/json": {
                    "example": {
                        "type": "https://httpstatuses.io/401",
                        "title": "Unauthorized",
                        "status": 401,
                        "detail": "Invalid API key"
                    }
                }
            }
        },
    }
)

# Add middleware
setup_cors(app)
app.add_middleware(LoggingMiddleware)

# Include API router
app.include_router(api_router, prefix=settings.API_V1_STR)


# Exception handlers
@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    """Handle HTTP exceptions with RFC 9457 Problem Details format.
    
    Args:
        request: Current request
        exc: HTTP exception
        
    Returns:
        JSON error response
    """
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "type": f"https://httpstatuses.io/{exc.status_code}",
            "title": exc.detail,
            "status": exc.status_code,
            "detail": exc.detail,
            "instance": str(request.url.path),
        },
        headers=getattr(exc, "headers", None),
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Handle validation errors with detailed field errors.
    
    Args:
        request: Current request
        exc: Validation exception
        
    Returns:
        JSON error response with field details
    """
    errors = {}
    for error in exc.errors():
        field_path = ".".join(str(loc) for loc in error["loc"][1:])  # Skip 'body' prefix
        if field_path not in errors:
            errors[field_path] = []
        errors[field_path].append(error["msg"])
    
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "type": "https://httpstatuses.io/422",
            "title": "Validation Error",
            "status": 422,
            "detail": "The request body contains invalid data",
            "instance": str(request.url.path),
            "errors": errors,
        }
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Handle unexpected exceptions.
    
    Args:
        request: Current request
        exc: Exception
        
    Returns:
        JSON error response
    """
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    
    # In production, don't expose internal errors
    if settings.DEBUG:
        detail = str(exc)
    else:
        detail = "An internal error occurred"
    
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "type": "https://httpstatuses.io/500",
            "title": "Internal Server Error",
            "status": 500,
            "detail": detail,
            "instance": str(request.url.path),
        }
    )


# Root endpoint
@app.get("/", include_in_schema=False)
async def root() -> Dict[str, Any]:
    """Root endpoint with API information.
    
    Returns:
        API information
    """
    return {
        "name": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "docs": "/docs",
        "openapi": f"{settings.API_V1_STR}/openapi.json",
        "health": f"{settings.API_V1_STR}/health",
    }


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower(),
    )