"""Rate limiting middleware."""

import time
from typing import Dict, Tuple, Optional
from collections import defaultdict
from datetime import datetime, timedelta
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from fastapi import status
from app.core.config import settings


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Simple in-memory rate limiting middleware.
    
    In production, use Redis or similar for distributed rate limiting.
    """
    
    def __init__(self, app, calls_per_minute: int = 60, calls_per_hour: int = 1000):
        """Initialize rate limiter.
        
        Args:
            app: FastAPI application
            calls_per_minute: Maximum calls per minute per API key
            calls_per_hour: Maximum calls per hour per API key
        """
        super().__init__(app)
        self.calls_per_minute = calls_per_minute
        self.calls_per_hour = calls_per_hour
        # In-memory storage: {api_key: [(timestamp, count)]}
        self.calls: Dict[str, list] = defaultdict(list)
    
    async def dispatch(self, request: Request, call_next):
        """Check rate limits before processing request.
        
        Args:
            request: Incoming request
            call_next: Next middleware or endpoint
            
        Returns:
            Response or rate limit error
        """
        if not settings.RATE_LIMIT_ENABLED:
            return await call_next(request)
        
        # Skip rate limiting for health checks
        if request.url.path in ["/health", "/api/v1/health", "/docs", "/redoc", "/openapi.json"]:
            return await call_next(request)
        
        # Get API key from header
        api_key = request.headers.get(settings.API_KEY_NAME, "anonymous")
        
        # Check rate limits
        now = time.time()
        is_allowed, retry_after = self._check_rate_limit(api_key, now)
        
        if not is_allowed:
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "type": "https://httpstatuses.io/429",
                    "title": "Too Many Requests",
                    "status": 429,
                    "detail": "Rate limit exceeded",
                    "instance": request.url.path,
                    "retry_after": retry_after
                },
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit-Minute": str(self.calls_per_minute),
                    "X-RateLimit-Limit-Hour": str(self.calls_per_hour),
                }
            )
        
        # Process request
        response = await call_next(request)
        
        # Add rate limit headers
        minute_remaining, hour_remaining = self._get_remaining_calls(api_key, now)
        response.headers["X-RateLimit-Limit-Minute"] = str(self.calls_per_minute)
        response.headers["X-RateLimit-Remaining-Minute"] = str(minute_remaining)
        response.headers["X-RateLimit-Limit-Hour"] = str(self.calls_per_hour)
        response.headers["X-RateLimit-Remaining-Hour"] = str(hour_remaining)
        
        return response
    
    def _check_rate_limit(self, api_key: str, now: float) -> Tuple[bool, Optional[int]]:
        """Check if request is within rate limits.
        
        Args:
            api_key: API key or identifier
            now: Current timestamp
            
        Returns:
            Tuple of (is_allowed, retry_after_seconds)
        """
        # Clean old entries
        self._clean_old_entries(api_key, now)
        
        # Count calls in last minute and hour
        minute_ago = now - 60
        hour_ago = now - 3600
        
        minute_calls = sum(1 for ts in self.calls[api_key] if ts > minute_ago)
        hour_calls = len(self.calls[api_key])
        
        # Check minute limit
        if minute_calls >= self.calls_per_minute:
            oldest_minute_call = min(ts for ts in self.calls[api_key] if ts > minute_ago)
            retry_after = int(60 - (now - oldest_minute_call)) + 1
            return False, retry_after
        
        # Check hour limit
        if hour_calls >= self.calls_per_hour:
            oldest_hour_call = min(self.calls[api_key])
            retry_after = int(3600 - (now - oldest_hour_call)) + 1
            return False, retry_after
        
        # Add current call
        self.calls[api_key].append(now)
        return True, None
    
    def _clean_old_entries(self, api_key: str, now: float) -> None:
        """Remove entries older than 1 hour.
        
        Args:
            api_key: API key or identifier
            now: Current timestamp
        """
        hour_ago = now - 3600
        self.calls[api_key] = [ts for ts in self.calls[api_key] if ts > hour_ago]
    
    def _get_remaining_calls(self, api_key: str, now: float) -> Tuple[int, int]:
        """Get remaining calls for minute and hour windows.
        
        Args:
            api_key: API key or identifier
            now: Current timestamp
            
        Returns:
            Tuple of (minute_remaining, hour_remaining)
        """
        minute_ago = now - 60
        minute_calls = sum(1 for ts in self.calls[api_key] if ts > minute_ago)
        hour_calls = len(self.calls[api_key])
        
        minute_remaining = max(0, self.calls_per_minute - minute_calls)
        hour_remaining = max(0, self.calls_per_hour - hour_calls)
        
        return minute_remaining, hour_remaining