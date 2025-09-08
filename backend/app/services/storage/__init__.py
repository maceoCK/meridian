"""
Storage service for search results and content
"""
from .search_storage import SearchStorage, StorageResult
from .cache import ResultCache

__all__ = [
    "SearchStorage",
    "StorageResult",
    "ResultCache",
]