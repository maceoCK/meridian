"""
Tavily search provider implementation
"""
import logging
from typing import List, Optional, Dict, Any
from datetime import datetime
import httpx
from urllib.parse import urljoin

from ..base import SearchProvider, SearchConfig
from ..models import SearchResult, SearchMetadata, SearchResultType
from ..exceptions import (
    SearchException,
    ProviderAPIError,
    SearchTimeoutError,
    InvalidQueryError
)

logger = logging.getLogger(__name__)


class TavilyProvider(SearchProvider):
    """
    Tavily AI-powered search provider implementation.
    
    Tavily provides high-quality search results optimized for LLMs,
    with automatic content extraction and relevance scoring.
    """
    
    DEFAULT_API_URL = "https://api.tavily.com"
    API_VERSION = "v1"
    
    def __init__(self, config: SearchConfig):
        """Initialize Tavily provider with configuration"""
        super().__init__(config)
        
        # Set default API URL if not provided
        if not self.config.api_url:
            self.config.api_url = self.DEFAULT_API_URL
        
        # Initialize HTTP client
        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(self.config.timeout),
            headers={
                "User-Agent": "Meridian-AI-Agent/1.0",
                "Accept": "application/json",
            }
        )
    
    @property
    def provider_name(self) -> str:
        """Return the provider name"""
        return "tavily"
    
    @property
    def max_results_per_query(self) -> int:
        """Tavily supports up to 20 results per query"""
        return 20
    
    async def search(
        self,
        query: str,
        max_results: int = 10,
        search_depth: str = "basic",
        include_domains: Optional[List[str]] = None,
        exclude_domains: Optional[List[str]] = None,
        include_answer: bool = False,
        include_raw_content: bool = False,
        include_images: bool = False,
        **kwargs
    ) -> List[SearchResult]:
        """
        Perform a search using Tavily API.
        
        Args:
            query: Search query string
            max_results: Maximum number of results (1-20)
            search_depth: "basic" or "advanced" (advanced costs more)
            include_domains: List of domains to include
            exclude_domains: List of domains to exclude
            include_answer: Include AI-generated answer
            include_raw_content: Include raw HTML content
            include_images: Include images in results
            **kwargs: Additional parameters
            
        Returns:
            List of SearchResult objects
            
        Raises:
            SearchException: If search fails
        """
        # Validate inputs
        if not query or len(query.strip()) == 0:
            raise InvalidQueryError("Query cannot be empty")
        
        if max_results > self.max_results_per_query:
            logger.warning(
                f"Requested {max_results} results, but Tavily maximum is "
                f"{self.max_results_per_query}. Limiting to maximum."
            )
            max_results = self.max_results_per_query
        
        # Build request payload
        payload = {
            "api_key": self.config.api_key,
            "query": query,
            "max_results": max_results,
            "search_depth": search_depth,
            "include_answer": include_answer,
            "include_raw_content": include_raw_content,
            "include_images": include_images,
        }
        
        # Add optional parameters
        if include_domains:
            payload["include_domains"] = include_domains
        if exclude_domains:
            payload["exclude_domains"] = exclude_domains
        
        # Add any extra parameters from kwargs
        for key, value in kwargs.items():
            if key not in payload:
                payload[key] = value
        
        # Make API request
        try:
            url = urljoin(self.config.api_url, "/search")
            response = await self.client.post(url, json=payload)
            
            # Check response status
            if response.status_code != 200:
                error_msg = f"Tavily API error: {response.status_code}"
                try:
                    error_data = response.json()
                    error_msg = error_data.get("error", error_msg)
                except Exception:
                    error_msg = response.text
                
                raise ProviderAPIError(
                    error_msg,
                    status_code=response.status_code,
                    response_body=response.text
                )
            
            # Parse response
            data = response.json()
            
            # Update cost metrics
            self.metrics.total_cost += self._calculate_cost(search_depth)
            
            # Convert to SearchResult objects
            results = self._parse_results(data, query)
            
            logger.info(
                f"Tavily search completed: query='{query[:50]}...', "
                f"results={len(results)}, depth={search_depth}"
            )
            
            return results
            
        except httpx.TimeoutException:
            raise SearchTimeoutError(f"Tavily search timed out after {self.config.timeout}s")
        except httpx.RequestError as e:
            raise SearchException(f"Network error during Tavily search: {e}")
        except Exception as e:
            if isinstance(e, SearchException):
                raise
            raise SearchException(f"Unexpected error during Tavily search: {e}")
    
    def _parse_results(self, data: Dict[str, Any], query: str) -> List[SearchResult]:
        """
        Parse Tavily API response into SearchResult objects.
        
        Args:
            data: Raw API response data
            query: Original search query
            
        Returns:
            List of SearchResult objects
        """
        results = []
        
        # Extract request ID if available
        request_id = data.get("request_id")
        
        # Parse each result
        for idx, item in enumerate(data.get("results", [])):
            try:
                # Extract metadata
                metadata = SearchMetadata(
                    domain=self._extract_domain(item.get("url", "")),
                    published_date=self._parse_date(item.get("published_date")),
                    author=item.get("author"),
                    relevance_score=item.get("score", 0.0),
                    keywords=self._extract_keywords(item, query),
                )
                
                # Create SearchResult
                result = SearchResult(
                    url=item.get("url", ""),
                    title=item.get("title", ""),
                    snippet=item.get("content", ""),
                    content=item.get("raw_content") if item.get("raw_content") else None,
                    result_type=SearchResultType.WEB,
                    metadata=metadata,
                    provider=self.provider_name,
                    provider_rank=idx + 1,
                    provider_request_id=request_id,
                    raw_data=item,
                )
                
                results.append(result)
                
            except Exception as e:
                logger.warning(f"Failed to parse Tavily result: {e}")
                continue
        
        return results
    
    def _extract_domain(self, url: str) -> str:
        """Extract domain from URL"""
        from urllib.parse import urlparse
        try:
            parsed = urlparse(url)
            return parsed.netloc
        except Exception:
            return ""
    
    def _parse_date(self, date_str: Optional[str]) -> Optional[datetime]:
        """Parse date string to datetime"""
        if not date_str:
            return None
        
        try:
            # Try common date formats
            from dateutil import parser
            return parser.parse(date_str)
        except Exception:
            logger.debug(f"Could not parse date: {date_str}")
            return None
    
    def _extract_keywords(self, item: Dict[str, Any], query: str) -> List[str]:
        """Extract keywords from result"""
        keywords = []
        
        # Add query terms as keywords
        keywords.extend(query.lower().split())
        
        # Extract from title
        if item.get("title"):
            title_words = item["title"].lower().split()
            keywords.extend([w for w in title_words if len(w) > 3])
        
        # Deduplicate
        return list(set(keywords))[:10]
    
    def _calculate_cost(self, search_depth: str) -> float:
        """
        Calculate cost for a Tavily search.
        
        Args:
            search_depth: "basic" or "advanced"
            
        Returns:
            Cost in USD
        """
        # Tavily pricing (approximate)
        if search_depth == "advanced":
            return 0.005  # $0.005 per advanced search
        else:
            return 0.001  # $0.001 per basic search
    
    async def validate_config(self) -> bool:
        """
        Validate Tavily configuration by making a test request.
        
        Returns:
            True if configuration is valid
            
        Raises:
            SearchException: If configuration is invalid
        """
        if not self.config.api_key:
            raise SearchException("Tavily API key is required")
        
        # Try a simple search to validate the API key
        try:
            results = await self.search("test", max_results=1)
            return True
        except ProviderAPIError as e:
            if e.status_code == 401:
                raise SearchException("Invalid Tavily API key")
            raise
        except Exception as e:
            raise SearchException(f"Failed to validate Tavily config: {e}")
    
    async def get_usage_stats(self) -> Dict[str, Any]:
        """
        Get usage statistics from Tavily API.
        
        Returns:
            Dictionary with usage statistics
        """
        try:
            url = urljoin(self.config.api_url, "/usage")
            response = await self.client.get(
                url,
                params={"api_key": self.config.api_key}
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                logger.warning(f"Failed to get Tavily usage stats: {response.status_code}")
                return {}
                
        except Exception as e:
            logger.error(f"Error getting Tavily usage stats: {e}")
            return {}
    
    async def __aenter__(self):
        """Async context manager entry"""
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit - close HTTP client"""
        await self.client.aclose()