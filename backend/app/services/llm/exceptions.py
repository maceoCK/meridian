"""
Custom exceptions for LLM service
"""


class LLMException(Exception):
    """Base exception for LLM service"""
    pass


class RateLimitError(LLMException):
    """Raised when rate limit is exceeded"""
    def __init__(self, message: str, retry_after: int = None):
        super().__init__(message)
        self.retry_after = retry_after


class TokenLimitError(LLMException):
    """Raised when token limit is exceeded"""
    def __init__(self, message: str, tokens_used: int = None, limit: int = None):
        super().__init__(message)
        self.tokens_used = tokens_used
        self.limit = limit


class AuthenticationError(LLMException):
    """Raised when authentication fails"""
    pass


class ModelNotAvailableError(LLMException):
    """Raised when requested model is not available"""
    pass


class InvalidRequestError(LLMException):
    """Raised when request is invalid"""
    pass