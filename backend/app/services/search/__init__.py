"""
Search service package for web search providers
"""
from .base import SearchProvider, SearchConfig
from .models import SearchResult, SearchMetadata
from .factory import SearchProviderFactory
from .exceptions import (
    SearchException,
    ProviderNotFoundError,
    RateLimitError,
    SearchTimeoutError
)

# Import providers to register them
from . import providers

__all__ = [
    "SearchProvider",
    "SearchConfig",
    "SearchResult",
    "SearchMetadata",
    "SearchProviderFactory",
    "SearchException",
    "ProviderNotFoundError",
    "RateLimitError",
    "SearchTimeoutError",
]