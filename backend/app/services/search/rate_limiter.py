"""
Rate limiting for search providers
"""
import asyncio
import time
from typing import Optional
from collections import deque


class RateLimiter:
    """
    Token bucket rate limiter for controlling request rates.
    Thread-safe for async operations.
    """
    
    def __init__(self, max_requests: int, period_seconds: int):
        """
        Initialize rate limiter.
        
        Args:
            max_requests: Maximum requests allowed in period
            period_seconds: Time period in seconds
        """
        self.max_requests = max_requests
        self.period_seconds = period_seconds
        self.requests = deque()
        self._lock = asyncio.Lock()
    
    async def allow_request(self) -> bool:
        """
        Check if a request is allowed under current rate limits.
        
        Returns:
            True if request is allowed, False otherwise
        """
        async with self._lock:
            now = time.time()
            
            # Remove old requests outside the time window
            while self.requests and self.requests[0] <= now - self.period_seconds:
                self.requests.popleft()
            
            # Check if we can make a request
            if len(self.requests) < self.max_requests:
                self.requests.append(now)
                return True
            
            return False
    
    async def wait_if_needed(self) -> None:
        """
        Wait until a request can be made.
        Blocks until rate limit allows a request.
        """
        while not await self.allow_request():
            # Calculate wait time
            if self.requests:
                oldest_request = self.requests[0]
                wait_time = self.period_seconds - (time.time() - oldest_request)
                if wait_time > 0:
                    await asyncio.sleep(wait_time)
            else:
                await asyncio.sleep(0.1)
    
    def reset(self) -> None:
        """Reset the rate limiter"""
        self.requests.clear()
    
    def get_remaining_requests(self) -> int:
        """
        Get number of remaining requests in current period.
        
        Returns:
            Number of requests that can still be made
        """
        now = time.time()
        
        # Remove old requests
        while self.requests and self.requests[0] <= now - self.period_seconds:
            self.requests.popleft()
        
        return max(0, self.max_requests - len(self.requests))
    
    def get_reset_time(self) -> Optional[float]:
        """
        Get time until rate limit resets.
        
        Returns:
            Seconds until reset, or None if no requests made
        """
        if not self.requests:
            return None
        
        oldest_request = self.requests[0]
        reset_time = oldest_request + self.period_seconds
        return max(0, reset_time - time.time())