"""
Robots.txt parser and compliance checker
"""
import asyncio
from typing import Dict, Optional, Tuple
from urllib.parse import urlparse, urljoin
from urllib.robotparser import RobotFileParser
import httpx
import hashlib
import time
import logging

logger = logging.getLogger(__name__)


class RobotsChecker:
    """
    Checks robots.txt compliance for URLs.
    Caches parsed robots.txt files for efficiency.
    """
    
    def __init__(
        self,
        user_agent: str = "Meridian-Bot/1.0",
        cache_ttl: int = 3600,
        timeout: int = 10
    ):
        """
        Initialize robots checker.
        
        Args:
            user_agent: User agent string to check against
            cache_ttl: Cache time-to-live in seconds
            timeout: Timeout for fetching robots.txt
        """
        self.user_agent = user_agent
        self.cache_ttl = cache_ttl
        self.timeout = timeout
        self._cache: Dict[str, Tuple[RobotFileParser, float]] = {}
        self._lock = asyncio.Lock()
        self.client = httpx.AsyncClient(timeout=timeout)
    
    async def can_fetch(self, url: str) -> bool:
        """
        Check if URL can be fetched according to robots.txt.
        
        Args:
            url: URL to check
            
        Returns:
            True if fetching is allowed
        """
        try:
            parsed_url = urlparse(url)
            if not parsed_url.scheme or not parsed_url.netloc:
                logger.warning(f"Invalid URL for robots check: {url}")
                return True  # Allow if URL is malformed
            
            # Get robots.txt URL
            robots_url = f"{parsed_url.scheme}://{parsed_url.netloc}/robots.txt"
            
            # Get or fetch robots parser
            parser = await self._get_robots_parser(robots_url)
            
            if parser is None:
                # No robots.txt or error fetching it - allow by default
                return True
            
            # Check if fetching is allowed
            can_fetch = parser.can_fetch(self.user_agent, url)
            
            logger.debug(
                f"Robots check for {url}: {'allowed' if can_fetch else 'disallowed'}"
            )
            
            return can_fetch
            
        except Exception as e:
            logger.error(f"Error checking robots.txt for {url}: {e}")
            # Allow on error (fail open)
            return True
    
    async def get_crawl_delay(self, url: str) -> Optional[float]:
        """
        Get crawl delay for a domain from robots.txt.
        
        Args:
            url: URL to check
            
        Returns:
            Crawl delay in seconds, or None if not specified
        """
        try:
            parsed_url = urlparse(url)
            robots_url = f"{parsed_url.scheme}://{parsed_url.netloc}/robots.txt"
            
            parser = await self._get_robots_parser(robots_url)
            
            if parser and hasattr(parser, 'crawl_delay'):
                delay = parser.crawl_delay(self.user_agent)
                if delay:
                    return float(delay)
            
            return None
            
        except Exception as e:
            logger.error(f"Error getting crawl delay for {url}: {e}")
            return None
    
    async def _get_robots_parser(self, robots_url: str) -> Optional[RobotFileParser]:
        """
        Get robots parser from cache or fetch it.
        
        Args:
            robots_url: URL of robots.txt file
            
        Returns:
            RobotFileParser instance or None
        """
        async with self._lock:
            # Check cache
            cache_key = self._get_cache_key(robots_url)
            
            if cache_key in self._cache:
                parser, timestamp = self._cache[cache_key]
                if time.time() - timestamp < self.cache_ttl:
                    return parser
                else:
                    # Cache expired, remove it
                    del self._cache[cache_key]
            
            # Fetch robots.txt
            parser = await self._fetch_robots(robots_url)
            
            if parser:
                # Cache the parser
                self._cache[cache_key] = (parser, time.time())
            
            return parser
    
    async def _fetch_robots(self, robots_url: str) -> Optional[RobotFileParser]:
        """
        Fetch and parse robots.txt file.
        
        Args:
            robots_url: URL of robots.txt
            
        Returns:
            Parsed RobotFileParser or None
        """
        try:
            response = await self.client.get(
                robots_url,
                follow_redirects=True,
                headers={"User-Agent": self.user_agent}
            )
            
            if response.status_code == 404:
                # No robots.txt - this is fine
                logger.debug(f"No robots.txt found at {robots_url}")
                return None
            
            if response.status_code != 200:
                logger.warning(
                    f"Failed to fetch robots.txt from {robots_url}: "
                    f"status {response.status_code}"
                )
                return None
            
            # Parse robots.txt
            parser = RobotFileParser()
            parser.set_url(robots_url)
            
            # Parse the content
            lines = response.text.splitlines()
            parser.parse(lines)
            
            logger.info(f"Successfully fetched and parsed robots.txt from {robots_url}")
            return parser
            
        except httpx.TimeoutException:
            logger.warning(f"Timeout fetching robots.txt from {robots_url}")
            return None
        except Exception as e:
            logger.error(f"Error fetching robots.txt from {robots_url}: {e}")
            return None
    
    def _get_cache_key(self, robots_url: str) -> str:
        """Generate cache key for robots URL."""
        return hashlib.md5(robots_url.encode()).hexdigest()
    
    def clear_cache(self):
        """Clear the robots.txt cache."""
        self._cache.clear()
        logger.info("Cleared robots.txt cache")
    
    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()