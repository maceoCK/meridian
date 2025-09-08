"""Application configuration management."""

from typing import Optional, List, Any
from functools import lru_cache
from pydantic import field_validator, Field
from pydantic_settings import BaseSettings
from pydantic.networks import PostgresDsn
from pathlib import Path


class Settings(BaseSettings):
    """Application settings with environment variable support."""
    
    model_config = {
        "extra": "ignore",  # Ignore extra environment variables
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": True
    }
    
    # API Configuration
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "Meridian AI Agent System"
    VERSION: str = "0.1.0"
    DEBUG: bool = False
    
    # Server Configuration
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    
    # Security
    API_KEY_NAME: str = "X-API-Key"
    API_KEYS: List[str] = Field(default_factory=list)
    SECRET_KEY: str = Field(..., env="SECRET_KEY")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # CORS
    BACKEND_CORS_ORIGINS: List[str] = Field(default_factory=lambda: ["*"])
    
    @field_validator("BACKEND_CORS_ORIGINS", mode='before')
    @classmethod
    def assemble_cors_origins(cls, v: str | List[str]) -> List[str]:
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",")]
        elif isinstance(v, (list, str)):
            return v
        raise ValueError(v)
    
    # Database
    DATABASE_URL: PostgresDsn = Field(..., env="DATABASE_URL")
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_PRE_PING: bool = True
    DB_ECHO: bool = False
    
    # Redis (for rate limiting and caching)
    REDIS_URL: Optional[str] = None
    
    # Rate Limiting (disabled)
    RATE_LIMIT_ENABLED: bool = False
    RATE_LIMIT_PER_MINUTE: int = 60
    RATE_LIMIT_PER_HOUR: int = 1000
    
    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"  # "json" or "text"
    
    # LLM Configuration (OpenRouter)
    OPENROUTER_API_KEY: Optional[str] = None
    OPENROUTER_API_URL: str = "https://openrouter.ai/api/v1"
    LLM_DEFAULT_MODEL: str = "anthropic/claude-3-haiku"
    LLM_QUALITY_MODEL: str = "anthropic/claude-3-sonnet"
    LLM_MAX_TOKENS: int = 4000
    LLM_TEMPERATURE: float = 0.7
    LLM_APP_NAME: str = "Meridian AI Agent"
    LLM_SITE_URL: str = "https://meridian.ai"
    
    # Cost Management
    DAILY_LLM_BUDGET: float = 10.0
    MAX_COST_PER_REQUEST: float = 0.50
    
    # Embedding Configuration
    EMBEDDING_MODEL: str = "BAAI/bge-small-en-v1.5"
    EMBEDDING_DIMENSION: int = 384
    
    # ChromaDB Configuration
    CHROMA_PERSIST_DIR: Path = Path("/tmp/meridian/chroma")
    CHROMA_COLLECTION_NAME: str = "meridian_insights"
    
    # File Processing
    MAX_FILE_SIZE_MB: int = 50
    ALLOWED_FILE_TYPES: List[str] = Field(
        default_factory=lambda: [".txt", ".md", ".json", ".csv", ".pdf", ".docx"]
    )
    
    # Run Configuration
    DEFAULT_RUN_BATCH_SIZE: int = 100
    MAX_CONCURRENT_AGENTS: int = 5
    RUN_TIMEOUT_SECONDS: int = 3600  # 1 hour
    
    # Search Providers
    TAVILY_API_KEY: Optional[str] = None
    TAVILY_API_URL: str = "https://api.tavily.com"
    TAVILY_RATE_LIMIT: int = 100
    TAVILY_RATE_PERIOD: int = 60
    TAVILY_TIMEOUT: int = 30
    TAVILY_MAX_RETRIES: int = 3
    TAVILY_COST_PER_REQUEST: float = 0.001


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


settings = get_settings()