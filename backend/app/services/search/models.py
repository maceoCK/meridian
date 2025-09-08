"""
Data models for search functionality
"""
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


class SearchResultType(str, Enum):
    """Types of search results"""
    WEB = "web"
    NEWS = "news"
    ACADEMIC = "academic"
    SOCIAL = "social"
    VIDEO = "video"
    IMAGE = "image"


@dataclass
class SearchMetadata:
    """Metadata for a search result"""
    domain: str
    published_date: Optional[datetime] = None
    author: Optional[str] = None
    language: Optional[str] = None
    country: Optional[str] = None
    keywords: List[str] = field(default_factory=list)
    categories: List[str] = field(default_factory=list)
    domain_authority: Optional[float] = None  # 0-100 score
    relevance_score: Optional[float] = None  # Provider's relevance score
    sentiment: Optional[str] = None  # positive, negative, neutral
    reading_time_minutes: Optional[int] = None
    word_count: Optional[int] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage"""
        return {
            "domain": self.domain,
            "published_date": (
                self.published_date.isoformat() if self.published_date else None
            ),
            "author": self.author,
            "language": self.language,
            "country": self.country,
            "keywords": self.keywords,
            "categories": self.categories,
            "domain_authority": self.domain_authority,
            "relevance_score": self.relevance_score,
            "sentiment": self.sentiment,
            "reading_time_minutes": self.reading_time_minutes,
            "word_count": self.word_count,
        }


@dataclass
class SearchResult:
    """Standardized search result from any provider"""
    url: str
    title: str
    snippet: str
    content: Optional[str] = None  # Full content if available
    result_type: SearchResultType = SearchResultType.WEB
    metadata: Optional[SearchMetadata] = None
    provider: Optional[str] = None
    provider_rank: Optional[int] = None  # Position in provider results
    provider_request_id: Optional[str] = None
    fetched_at: datetime = field(default_factory=datetime.now)
    raw_data: Optional[Dict[str, Any]] = None  # Original provider response
    
    def __post_init__(self):
        """Validate and process after initialization"""
        # Ensure URL is valid
        if not self.url or not self.url.startswith(("http://", "https://")):
            raise ValueError(f"Invalid URL: {self.url}")
        
        # Extract domain for metadata if not set
        if self.metadata and not self.metadata.domain:
            from urllib.parse import urlparse
            parsed = urlparse(self.url)
            self.metadata.domain = parsed.netloc
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage"""
        return {
            "url": self.url,
            "title": self.title,
            "snippet": self.snippet,
            "content": self.content,
            "result_type": self.result_type.value,
            "metadata": self.metadata.to_dict() if self.metadata else None,
            "provider": self.provider,
            "provider_rank": self.provider_rank,
            "provider_request_id": self.provider_request_id,
            "fetched_at": self.fetched_at.isoformat(),
            "raw_data": self.raw_data,
        }
    
    def calculate_quality_score(self) -> float:
        """
        Calculate a quality score for this result.
        
        Returns:
            Quality score between 0 and 1
        """
        score = 0.0
        weight_total = 0.0
        
        # Title and snippet quality
        if self.title and len(self.title) > 10:
            score += 0.2
            weight_total += 0.2
        
        if self.snippet and len(self.snippet) > 50:
            score += 0.2
            weight_total += 0.2
        
        # Content availability
        if self.content and len(self.content) > 100:
            score += 0.3
            weight_total += 0.3
        
        # Metadata quality
        if self.metadata:
            if self.metadata.domain_authority:
                score += (self.metadata.domain_authority / 100) * 0.15
                weight_total += 0.15
            
            if self.metadata.relevance_score:
                score += self.metadata.relevance_score * 0.15
                weight_total += 0.15
        
        return score / weight_total if weight_total > 0 else 0.0


@dataclass
class SearchConfig:
    """Configuration for a search provider"""
    api_key: Optional[str] = None
    api_url: Optional[str] = None
    timeout: int = 30  # seconds
    max_retries: int = 3
    rate_limit: Optional[int] = None  # requests per period
    rate_limit_period: Optional[int] = None  # seconds
    cost_per_request: float = 0.0
    extra_params: Dict[str, Any] = field(default_factory=dict)
    
    @classmethod
    def from_env(cls, provider: str) -> "SearchConfig":
        """
        Create configuration from environment variables.
        
        Args:
            provider: Provider name (e.g., 'tavily', 'serper')
            
        Returns:
            SearchConfig instance
        """
        import os
        
        prefix = provider.upper()
        
        return cls(
            api_key=os.getenv(f"{prefix}_API_KEY"),
            api_url=os.getenv(f"{prefix}_API_URL"),
            timeout=int(os.getenv(f"{prefix}_TIMEOUT", "30")),
            max_retries=int(os.getenv(f"{prefix}_MAX_RETRIES", "3")),
            rate_limit=int(os.getenv(f"{prefix}_RATE_LIMIT", "100")),
            rate_limit_period=int(os.getenv(f"{prefix}_RATE_PERIOD", "60")),
            cost_per_request=float(os.getenv(f"{prefix}_COST_PER_REQUEST", "0.0")),
        )
    
    def validate(self) -> bool:
        """
        Validate configuration.
        
        Returns:
            True if configuration is valid
            
        Raises:
            ValueError: If configuration is invalid
        """
        if not self.api_key:
            raise ValueError("API key is required")
        
        if self.timeout <= 0:
            raise ValueError("Timeout must be positive")
        
        if self.max_retries < 0:
            raise ValueError("Max retries must be non-negative")
        
        return True