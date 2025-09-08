"""
Main content fetching service
"""
import asyncio
import hashlib
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Dict, Any, List, Set
from urllib.parse import urlparse, urljoin
import httpx
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type
)

from .robots import RobotsChecker
from .headers import HeaderManager

logger = logging.getLogger(__name__)


@dataclass
class FetchResult:
    """Result of fetching a URL"""
    url: str
    final_url: str  # After redirects
    content: str
    content_type: str
    status_code: int
    headers: Dict[str, str]
    fetch_time: datetime
    fetch_duration_ms: float
    content_hash: str
    size_bytes: int
    encoding: Optional[str] = None
    error: Optional[str] = None
    robots_checked: bool = True
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage"""
        return {
            "url": self.url,
            "final_url": self.final_url,
            "content_type": self.content_type,
            "status_code": self.status_code,
            "fetch_time": self.fetch_time.isoformat(),
            "fetch_duration_ms": self.fetch_duration_ms,
            "content_hash": self.content_hash,
            "size_bytes": self.size_bytes,
            "encoding": self.encoding,
            "error": self.error,
            "robots_checked": self.robots_checked,
        }


class ContentFetcher:
    """
    Fetches web content with robots.txt compliance,
    deduplication, and error handling.
    """
    
    def __init__(
        self,
        respect_robots: bool = True,
        max_redirects: int = 5,
        timeout: int = 30,
        max_content_size: int = 10 * 1024 * 1024,  # 10MB
        user_agent: Optional[str] = None,
        rotate_agents: bool = False,
        concurrent_fetches: int = 5,
    ):
        """
        Initialize content fetcher.
        
        Args:
            respect_robots: Whether to respect robots.txt
            max_redirects: Maximum number of redirects to follow
            timeout: Request timeout in seconds
            max_content_size: Maximum content size in bytes
            user_agent: Custom user agent
            rotate_agents: Whether to rotate user agents
            concurrent_fetches: Maximum concurrent fetches
        """
        self.respect_robots = respect_robots
        self.max_redirects = max_redirects
        self.timeout = timeout
        self.max_content_size = max_content_size
        self.concurrent_fetches = concurrent_fetches
        
        # Initialize components
        self.header_manager = HeaderManager(
            use_bot_agent=respect_robots,
            custom_user_agent=user_agent,
            rotate_agents=rotate_agents
        )
        
        self.robots_checker = RobotsChecker(
            user_agent=self.header_manager.get_bot_user_agent()
        )
        
        # HTTP client with custom settings
        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(timeout),
            follow_redirects=True,
            max_redirects=max_redirects,
            limits=httpx.Limits(
                max_keepalive_connections=10,
                max_connections=20,
            )
        )
        
        # Deduplication cache
        self._seen_hashes: Set[str] = set()
        self._semaphore = asyncio.Semaphore(concurrent_fetches)
        
        # Statistics
        self.stats = {
            "total_fetches": 0,
            "successful_fetches": 0,
            "failed_fetches": 0,
            "robots_blocked": 0,
            "duplicates_skipped": 0,
            "total_bytes": 0,
        }
    
    async def fetch(self, url: str) -> FetchResult:
        """
        Fetch content from a URL.
        
        Args:
            url: URL to fetch
            
        Returns:
            FetchResult with content and metadata
        """
        async with self._semaphore:
            return await self._fetch_single(url)
    
    async def _fetch_single(self, url: str) -> FetchResult:
        """
        Internal method to fetch a single URL.
        
        Args:
            url: URL to fetch
            
        Returns:
            FetchResult
        """
        start_time = datetime.now()
        self.stats["total_fetches"] += 1
        
        # Check robots.txt if enabled
        if self.respect_robots:
            can_fetch = await self.robots_checker.can_fetch(url)
            if not can_fetch:
                self.stats["robots_blocked"] += 1
                logger.info(f"Blocked by robots.txt: {url}")
                return FetchResult(
                    url=url,
                    final_url=url,
                    content="",
                    content_type="",
                    status_code=0,
                    headers={},
                    fetch_time=start_time,
                    fetch_duration_ms=0,
                    content_hash="",
                    size_bytes=0,
                    error="Blocked by robots.txt",
                    robots_checked=True,
                )
            
            # Respect crawl delay if specified
            crawl_delay = await self.robots_checker.get_crawl_delay(url)
            if crawl_delay:
                logger.debug(f"Respecting crawl delay of {crawl_delay}s for {url}")
                await asyncio.sleep(crawl_delay)
        
        try:
            # Fetch with retry
            result = await self._fetch_with_retry(url)
            
            # Calculate fetch duration
            fetch_duration = (datetime.now() - start_time).total_seconds() * 1000
            
            # Update statistics
            self.stats["successful_fetches"] += 1
            self.stats["total_bytes"] += result.size_bytes
            
            # Update fetch time and duration
            result.fetch_time = start_time
            result.fetch_duration_ms = fetch_duration
            result.robots_checked = self.respect_robots
            
            # Check for duplicates
            if result.content_hash in self._seen_hashes:
                self.stats["duplicates_skipped"] += 1
                logger.info(f"Duplicate content detected for {url}")
            else:
                self._seen_hashes.add(result.content_hash)
            
            return result
            
        except Exception as e:
            self.stats["failed_fetches"] += 1
            logger.error(f"Failed to fetch {url}: {e}")
            
            fetch_duration = (datetime.now() - start_time).total_seconds() * 1000
            
            return FetchResult(
                url=url,
                final_url=url,
                content="",
                content_type="",
                status_code=0,
                headers={},
                fetch_time=start_time,
                fetch_duration_ms=fetch_duration,
                content_hash="",
                size_bytes=0,
                error=str(e),
                robots_checked=self.respect_robots,
            )
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((httpx.TimeoutException, httpx.ConnectError))
    )
    async def _fetch_with_retry(self, url: str) -> FetchResult:
        """
        Fetch URL with retry logic.
        
        Args:
            url: URL to fetch
            
        Returns:
            FetchResult
        """
        headers = self.header_manager.get_headers(url)
        
        # Make request
        response = await self.client.get(url, headers=headers)
        
        # Check response size
        content_length = response.headers.get("content-length")
        if content_length and int(content_length) > self.max_content_size:
            raise ValueError(f"Content too large: {content_length} bytes")
        
        # Read content with size limit
        content = await self._read_limited_content(response)
        
        # Calculate content hash
        content_hash = hashlib.sha256(content.encode()).hexdigest()
        
        # Extract metadata
        content_type = response.headers.get("content-type", "text/html")
        encoding = response.encoding or "utf-8"
        
        return FetchResult(
            url=url,
            final_url=str(response.url),
            content=content,
            content_type=content_type,
            status_code=response.status_code,
            headers=dict(response.headers),
            fetch_time=datetime.now(),
            fetch_duration_ms=0,  # Will be updated
            content_hash=content_hash,
            size_bytes=len(content.encode()),
            encoding=encoding,
            error=None if response.status_code == 200 else f"HTTP {response.status_code}",
        )
    
    async def _read_limited_content(self, response: httpx.Response) -> str:
        """
        Read response content with size limit.
        
        Args:
            response: HTTP response
            
        Returns:
            Content string
        """
        content_bytes = b""
        async for chunk in response.aiter_bytes(chunk_size=8192):
            content_bytes += chunk
            if len(content_bytes) > self.max_content_size:
                raise ValueError(
                    f"Content exceeds maximum size of {self.max_content_size} bytes"
                )
        
        # Decode content
        encoding = response.encoding or "utf-8"
        try:
            return content_bytes.decode(encoding)
        except UnicodeDecodeError:
            # Try common encodings
            for enc in ["utf-8", "latin-1", "cp1252"]:
                try:
                    return content_bytes.decode(enc)
                except UnicodeDecodeError:
                    continue
            # Last resort - decode with errors ignored
            return content_bytes.decode("utf-8", errors="ignore")
    
    async def fetch_batch(self, urls: List[str]) -> List[FetchResult]:
        """
        Fetch multiple URLs concurrently.
        
        Args:
            urls: List of URLs to fetch
            
        Returns:
            List of FetchResult objects
        """
        tasks = [self.fetch(url) for url in urls]
        results = await asyncio.gather(*tasks)
        return results
    
    def is_duplicate(self, content_hash: str) -> bool:
        """
        Check if content hash has been seen before.
        
        Args:
            content_hash: SHA256 hash of content
            
        Returns:
            True if duplicate
        """
        return content_hash in self._seen_hashes
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Get fetcher statistics.
        
        Returns:
            Dictionary of statistics
        """
        success_rate = 0
        if self.stats["total_fetches"] > 0:
            success_rate = (
                self.stats["successful_fetches"] / self.stats["total_fetches"]
            )
        
        return {
            **self.stats,
            "success_rate": success_rate,
            "avg_bytes_per_fetch": (
                self.stats["total_bytes"] / max(1, self.stats["successful_fetches"])
            ),
            "unique_content_count": len(self._seen_hashes),
        }
    
    async def close(self):
        """Clean up resources."""
        await self.client.aclose()
        await self.robots_checker.close()