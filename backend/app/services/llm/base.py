"""
Abstract base class for LLM providers
"""

from abc import ABC, abstractmethod
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
import logging

from .models import LLMRequest, LLMResponse, TokenUsage

logger = logging.getLogger(__name__)


@dataclass
class LLMConfig:
    """Configuration for LLM providers"""
    api_key: str
    api_url: str = "https://openrouter.ai/api/v1"
    model: str = "anthropic/claude-3-haiku"  # Default to fast, cheap model
    temperature: float = 0.7
    max_tokens: int = 4000
    timeout: int = 60
    max_retries: int = 3
    
    # Cost tracking
    cost_per_1k_input_tokens: float = 0.00025  # Default for Haiku
    cost_per_1k_output_tokens: float = 0.00125
    
    # OpenRouter specific
    app_name: str = "Meridian AI Agent"
    site_url: str = "https://meridian.ai"
    
    def validate(self):
        """Validate configuration"""
        if not self.api_key:
            raise ValueError("API key is required")
        if not self.model:
            raise ValueError("Model name is required")
        if self.temperature < 0 or self.temperature > 2:
            raise ValueError("Temperature must be between 0 and 2")
        if self.max_tokens < 1:
            raise ValueError("Max tokens must be positive")


class LLMProvider(ABC):
    """Abstract base class for LLM providers"""
    
    def __init__(self, config: LLMConfig):
        """Initialize provider with configuration"""
        self.config = config
        self.config.validate()
        self._setup_client()
        
        # Metrics tracking
        self.total_requests = 0
        self.total_tokens_used = 0
        self.total_cost = 0.0
        self.errors = 0
        
    @abstractmethod
    def _setup_client(self):
        """Setup the API client"""
        pass
    
    @abstractmethod
    async def complete(self, request: LLMRequest) -> LLMResponse:
        """
        Send completion request to LLM
        
        Args:
            request: LLM request with prompt and parameters
            
        Returns:
            LLMResponse with generated text and metadata
        """
        pass
    
    @abstractmethod
    async def complete_streaming(self, request: LLMRequest):
        """
        Stream completion response from LLM
        
        Args:
            request: LLM request with prompt and parameters
            
        Yields:
            Chunks of generated text
        """
        pass
    
    def calculate_cost(self, usage: TokenUsage) -> float:
        """
        Calculate cost based on token usage
        
        Args:
            usage: Token usage information
            
        Returns:
            Cost in USD
        """
        input_cost = (usage.input_tokens / 1000) * self.config.cost_per_1k_input_tokens
        output_cost = (usage.output_tokens / 1000) * self.config.cost_per_1k_output_tokens
        return input_cost + output_cost
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get provider metrics"""
        return {
            "total_requests": self.total_requests,
            "total_tokens": self.total_tokens_used,
            "total_cost": round(self.total_cost, 4),
            "error_rate": self.errors / max(self.total_requests, 1),
            "avg_tokens_per_request": self.total_tokens_used / max(self.total_requests, 1)
        }
    
    def reset_metrics(self):
        """Reset metrics"""
        self.total_requests = 0
        self.total_tokens_used = 0
        self.total_cost = 0.0
        self.errors = 0
    
    async def validate_connection(self) -> bool:
        """
        Validate connection to LLM provider
        
        Returns:
            True if connection is valid
        """
        try:
            test_request = LLMRequest(
                prompt="Say 'OK' if you can read this.",
                max_tokens=10,
                temperature=0
            )
            response = await self.complete(test_request)
            return bool(response.text)
        except Exception as e:
            logger.error(f"Connection validation failed: {e}")
            return False