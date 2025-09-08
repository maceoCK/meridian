"""Security utilities for API authentication."""

import secrets
from typing import Optional
from fastapi import HTTPException, Security, status
from fastapi.security import APIKeyHeader
from .config import settings


api_key_header = APIKeyHeader(
    name=settings.API_KEY_NAME,
    auto_error=False
)


def get_api_key_from_header(api_key: Optional[str] = Security(api_key_header)) -> Optional[str]:
    """Extract API key from request header."""
    return api_key


def verify_api_key(api_key: Optional[str] = Security(api_key_header)) -> str:
    """Verify API key from request header.
    
    Args:
        api_key: API key from header
        
    Returns:
        The verified API key
        
    Raises:
        HTTPException: If API key is invalid or missing
    """
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "type": "https://httpstatuses.io/401",
                "title": "Unauthorized",
                "status": 401,
                "detail": "API key is missing",
                "instance": "/api/v1"
            },
            headers={"WWW-Authenticate": "API-Key"},
        )
    
    # In production, use constant-time comparison
    if not settings.API_KEYS or not secrets.compare_digest(
        api_key, 
        next((key for key in settings.API_KEYS if secrets.compare_digest(key, api_key)), "")
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "type": "https://httpstatuses.io/401",
                "title": "Unauthorized",
                "status": 401,
                "detail": "Invalid API key",
                "instance": "/api/v1"
            },
            headers={"WWW-Authenticate": "API-Key"},
        )
    
    return api_key


def generate_api_key(length: int = 32) -> str:
    """Generate a secure random API key.
    
    Args:
        length: Length of the API key
        
    Returns:
        A secure random API key
    """
    return secrets.token_urlsafe(length)