"""Request/response logging middleware."""

import time
import uuid
import json
import logging
from typing import Callable, Dict, Any
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import Message
from app.core.config import settings


logger = logging.getLogger(__name__)


class LoggingMiddleware(BaseHTTPMiddleware):
    """Middleware for logging requests and responses with correlation IDs."""
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Process request and response with logging.
        
        Args:
            request: Incoming request
            call_next: Next middleware or endpoint
            
        Returns:
            Response from the endpoint
        """
        # Generate correlation ID
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id
        
        # Log request
        start_time = time.time()
        
        request_log = {
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "query_params": dict(request.query_params),
            "client_host": request.client.host if request.client else None,
            "user_agent": request.headers.get("user-agent"),
        }
        
        if settings.LOG_LEVEL == "DEBUG":
            # In debug mode, log headers (excluding sensitive ones)
            headers = dict(request.headers)
            sensitive_headers = ["authorization", "x-api-key", "cookie"]
            for header in sensitive_headers:
                if header in headers:
                    headers[header] = "***"
            request_log["headers"] = headers
        
        logger.info(f"Request started: {json.dumps(request_log)}")
        
        # Process request
        try:
            response = await call_next(request)
        except Exception as e:
            # Log error
            process_time = time.time() - start_time
            error_log = {
                "request_id": request_id,
                "error": str(e),
                "error_type": type(e).__name__,
                "process_time": f"{process_time:.3f}s",
            }
            logger.error(f"Request failed: {json.dumps(error_log)}")
            raise
        
        # Log response
        process_time = time.time() - start_time
        response_log = {
            "request_id": request_id,
            "status_code": response.status_code,
            "process_time": f"{process_time:.3f}s",
        }
        
        # Add correlation ID to response headers
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Process-Time"] = f"{process_time:.3f}"
        
        log_level = logging.INFO if response.status_code < 400 else logging.WARNING
        logger.log(log_level, f"Request completed: {json.dumps(response_log)}")
        
        return response


def get_request_id(request: Request) -> str:
    """Get request ID from request state.
    
    Args:
        request: Current request
        
    Returns:
        Request ID or 'unknown' if not set
    """
    return getattr(request.state, "request_id", "unknown")