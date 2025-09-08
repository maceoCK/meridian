"""
Caching layer for search results
"""
import json
import hashlib
import logging
from typing import Optional, List, Any
from datetime import datetime, timedelta
import redis
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)


class ResultCache:
    """
    Redis-based cache for search results.
    """
    
    def __init__(
        self,
        redis_url: str = "redis://localhost:6379/0",
        ttl_seconds: int = 3600,
        max_results_per_query: int = 100,
        enabled: bool = True
    ):
        """
        Initialize result cache.
        
        Args:
            redis_url: Redis connection URL
            ttl_seconds: Time-to-live for cached results
            max_results_per_query: Maximum results to cache per query
            enabled: Whether caching is enabled
        """
        self.ttl_seconds = ttl_seconds
        self.max_results_per_query = max_results_per_query
        self.enabled = enabled
        
        if self.enabled:
            try:
                self.redis_client = redis.from_url(redis_url, decode_responses=True)
                # Test connection
                self.redis_client.ping()
                logger.info(f"Connected to Redis cache at {redis_url}")
            except (RedisError, Exception) as e:
                logger.error(f"Failed to connect to Redis: {e}")
                self.enabled = False
                self.redis_client = None
        else:
            self.redis_client = None
    
    def get_cache_key(self, query: str, provider: str = "all") -> str:
        """
        Generate cache key for a query.
        
        Args:
            query: Search query
            provider: Search provider name
            
        Returns:
            Cache key string
        """
        # Normalize query
        normalized = query.lower().strip()
        # Create hash
        query_hash = hashlib.md5(f"{provider}:{normalized}".encode()).hexdigest()
        return f"search:results:{query_hash}"
    
    def get_results(self, query: str, provider: str = "all") -> Optional[List[dict]]:
        """
        Get cached results for a query.
        
        Args:
            query: Search query
            provider: Search provider name
            
        Returns:
            List of cached results or None
        """
        if not self.enabled or not self.redis_client:
            return None
        
        try:
            cache_key = self.get_cache_key(query, provider)
            
            # Get cached data
            cached_data = self.redis_client.get(cache_key)
            if cached_data:
                results = json.loads(cached_data)
                logger.debug(f"Cache hit for query: {query[:50]}...")
                return results
            
            logger.debug(f"Cache miss for query: {query[:50]}...")
            return None
            
        except (RedisError, json.JSONDecodeError) as e:
            logger.error(f"Error retrieving from cache: {e}")
            return None
    
    def set_results(
        self,
        query: str,
        results: List[dict],
        provider: str = "all",
        ttl: Optional[int] = None
    ) -> bool:
        """
        Cache search results.
        
        Args:
            query: Search query
            results: List of results to cache
            provider: Search provider name
            ttl: Optional custom TTL in seconds
            
        Returns:
            True if cached successfully
        """
        if not self.enabled or not self.redis_client:
            return False
        
        try:
            cache_key = self.get_cache_key(query, provider)
            
            # Limit number of results
            results_to_cache = results[:self.max_results_per_query]
            
            # Add metadata
            cache_data = {
                "query": query,
                "provider": provider,
                "cached_at": datetime.now().isoformat(),
                "result_count": len(results_to_cache),
                "results": results_to_cache,
            }
            
            # Store in Redis
            ttl = ttl or self.ttl_seconds
            self.redis_client.setex(
                cache_key,
                ttl,
                json.dumps(cache_data, default=str)
            )
            
            logger.debug(f"Cached {len(results_to_cache)} results for query: {query[:50]}...")
            return True
            
        except (RedisError, Exception) as e:
            logger.error(f"Error caching results: {e}")
            return False
    
    def invalidate_query(self, query: str, provider: str = "all") -> bool:
        """
        Invalidate cached results for a query.
        
        Args:
            query: Search query
            provider: Search provider name
            
        Returns:
            True if invalidated successfully
        """
        if not self.enabled or not self.redis_client:
            return False
        
        try:
            cache_key = self.get_cache_key(query, provider)
            deleted = self.redis_client.delete(cache_key)
            
            if deleted:
                logger.debug(f"Invalidated cache for query: {query[:50]}...")
            
            return bool(deleted)
            
        except RedisError as e:
            logger.error(f"Error invalidating cache: {e}")
            return False
    
    def clear_all(self) -> bool:
        """
        Clear all cached results.
        
        Returns:
            True if cleared successfully
        """
        if not self.enabled or not self.redis_client:
            return False
        
        try:
            # Find all search result keys
            pattern = "search:results:*"
            keys = self.redis_client.keys(pattern)
            
            if keys:
                deleted = self.redis_client.delete(*keys)
                logger.info(f"Cleared {deleted} cached results")
            else:
                logger.info("No cached results to clear")
            
            return True
            
        except RedisError as e:
            logger.error(f"Error clearing cache: {e}")
            return False
    
    def get_cache_stats(self) -> dict:
        """
        Get cache statistics.
        
        Returns:
            Dictionary of cache statistics
        """
        if not self.enabled or not self.redis_client:
            return {"enabled": False}
        
        try:
            # Get cache keys
            pattern = "search:results:*"
            keys = self.redis_client.keys(pattern)
            
            # Get memory usage (approximate)
            total_size = 0
            for key in keys[:100]:  # Sample first 100
                value = self.redis_client.get(key)
                if value:
                    total_size += len(value)
            
            # Extrapolate if more keys
            if len(keys) > 100:
                total_size = total_size * len(keys) // 100
            
            return {
                "enabled": True,
                "total_cached_queries": len(keys),
                "approx_memory_bytes": total_size,
                "ttl_seconds": self.ttl_seconds,
            }
            
        except RedisError as e:
            logger.error(f"Error getting cache stats: {e}")
            return {"enabled": True, "error": str(e)}