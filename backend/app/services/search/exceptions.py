"""
Custom exceptions for search functionality
"""


class SearchException(Exception):
    """Base exception for search-related errors"""
    pass


class ProviderNotFoundError(SearchException):
    """Raised when a search provider is not found or registered"""
    pass


class ProviderConfigError(SearchException):
    """Raised when provider configuration is invalid"""
    pass


class RateLimitError(SearchException):
    """Raised when rate limit is exceeded"""
    pass


class SearchTimeoutError(SearchException):
    """Raised when search request times out"""
    pass


class InvalidQueryError(SearchException):
    """Raised when search query is invalid"""
    pass


class ProviderAPIError(SearchException):
    """Raised when provider API returns an error"""
    def __init__(self, message: str, status_code: int = None, response_body: str = None):
        super().__init__(message)
        self.status_code = status_code
        self.response_body = response_body


class ContentFetchError(SearchException):
    """Raised when content fetching fails"""
    pass


class ContentParseError(SearchException):
    """Raised when content parsing fails"""
    pass