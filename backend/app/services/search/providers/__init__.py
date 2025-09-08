"""
Search provider implementations
"""
from .tavily import TavilyProvider

__all__ = ["TavilyProvider"]

# Auto-register providers
from ..factory import SearchProviderFactory

SearchProviderFactory.register("tavily", TavilyProvider)