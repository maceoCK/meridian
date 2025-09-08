"""
Abstract base class for search providers
"""
from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
from datetime import datetime
import asyncio
from dataclasses import dataclass

from .models import SearchResult, SearchConfig
from .exceptions import SearchException, RateLimitError


@dataclass
class ProviderMetrics:
    """Metrics for provider performance tracking"""
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    total_cost: float = 0.0
    avg_latency_ms: float = 0.0
    last_request_time: Optional[datetime] = None


class SearchProvider(ABC):
    """
    Abstract base class for all search providers.
    Defines the interface that all providers must implement.
    """
    
    def __init__(self, config: SearchConfig):
        """
        Initialize the search provider with configuration.
        
        Args:
            config: Provider-specific configuration
        """
        self.config = config
        self.metrics = ProviderMetrics()
        self._rate_limiter = None
        self._initialize_rate_limiter()
    
    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Return the name of the provider"""
        pass
    
    @property
    @abstractmethod
    def max_results_per_query(self) -> int:
        """Return maximum results this provider can return per query"""
        pass
    
    @abstractmethod
    async def search(
        self,
        query: str,
        max_results: int = 10,
        **kwargs
    ) -> List[SearchResult]:
        """
        Perform a search with the given query.
        
        Args:
            query: The search query string
            max_results: Maximum number of results to return
            **kwargs: Additional provider-specific parameters
            
        Returns:
            List of SearchResult objects
            
        Raises:
            SearchException: If search fails
            RateLimitError: If rate limit exceeded
        """
        pass
    
    @abstractmethod
    async def validate_config(self) -> bool:
        """
        Validate that the provider configuration is correct.
        
        Returns:
            True if configuration is valid
            
        Raises:
            SearchException: If configuration is invalid
        """
        pass
    
    async def search_with_retry(
        self,
        query: str,
        max_results: int = 10,
        max_retries: int = 3,
        **kwargs
    ) -> List[SearchResult]:
        """
        Search with automatic retry on failure.
        
        Args:
            query: The search query
            max_results: Maximum results to return
            max_retries: Maximum number of retry attempts
            **kwargs: Additional parameters
            
        Returns:
            List of search results
        """
        last_exception = None
        
        for attempt in range(max_retries):
            try:
                # Check rate limiting
                await self._check_rate_limit()
                
                # Record start time
                start_time = datetime.now()
                
                # Perform search
                results = await self.search(query, max_results, **kwargs)
                
                # Update metrics
                self._update_metrics(
                    success=True,
                    latency_ms=(datetime.now() - start_time).total_seconds() * 1000
                )
                
                return results
                
            except RateLimitError:
                # Don't retry on rate limit errors
                self._update_metrics(success=False)
                raise
                
            except SearchException as e:
                last_exception = e
                self._update_metrics(success=False)
                
                if attempt < max_retries - 1:
                    # Exponential backoff
                    wait_time = 2 ** attempt
                    await asyncio.sleep(wait_time)
                    continue
                    
        raise last_exception or SearchException("Search failed after retries")
    
    def _initialize_rate_limiter(self):
        """Initialize rate limiting based on configuration"""
        if self.config.rate_limit and self.config.rate_limit_period:
            from .rate_limiter import RateLimiter
            self._rate_limiter = RateLimiter(
                max_requests=self.config.rate_limit,
                period_seconds=self.config.rate_limit_period
            )
    
    async def _check_rate_limit(self):
        """Check if rate limit allows request"""
        if self._rate_limiter and not await self._rate_limiter.allow_request():
            raise RateLimitError(
                f"Rate limit exceeded for {self.provider_name}. "
                f"Max {self.config.rate_limit} requests per "
                f"{self.config.rate_limit_period} seconds"
            )
    
    def _update_metrics(self, success: bool, latency_ms: float = 0):
        """Update provider metrics"""
        self.metrics.total_requests += 1
        
        if success:
            self.metrics.successful_requests += 1
        else:
            self.metrics.failed_requests += 1
        
        if latency_ms > 0:
            # Update average latency
            current_avg = self.metrics.avg_latency_ms
            new_avg = (
                (current_avg * (self.metrics.successful_requests - 1) + latency_ms)
                / self.metrics.successful_requests
            )
            self.metrics.avg_latency_ms = new_avg
        
        self.metrics.last_request_time = datetime.now()
    
    def get_metrics(self) -> Dict[str, Any]:
        """
        Get current provider metrics.
        
        Returns:
            Dictionary containing provider metrics
        """
        return {
            "provider": self.provider_name,
            "total_requests": self.metrics.total_requests,
            "successful_requests": self.metrics.successful_requests,
            "failed_requests": self.metrics.failed_requests,
            "success_rate": (
                self.metrics.successful_requests / self.metrics.total_requests
                if self.metrics.total_requests > 0 else 0
            ),
            "avg_latency_ms": self.metrics.avg_latency_ms,
            "total_cost": self.metrics.total_cost,
            "last_request_time": (
                self.metrics.last_request_time.isoformat()
                if self.metrics.last_request_time else None
            )
        }
    
    async def health_check(self) -> bool:
        """
        Check if the provider is healthy and accessible.
        
        Returns:
            True if provider is healthy
        """
        try:
            await self.validate_config()
            # Perform a simple test search
            results = await self.search("test", max_results=1)
            return True
        except Exception:
            return False