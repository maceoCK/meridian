"""
Data models for LLM service
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


class LLMModel(str, Enum):
    """Available LLM models via OpenRouter"""
    # Anthropic models
    CLAUDE_3_OPUS = "anthropic/claude-3-opus"
    CLAUDE_3_SONNET = "anthropic/claude-3-sonnet"
    CLAUDE_3_HAIKU = "anthropic/claude-3-haiku"
    CLAUDE_2_1 = "anthropic/claude-2.1"
    
    # OpenAI models
    GPT_4_TURBO = "openai/gpt-4-turbo"
    GPT_4 = "openai/gpt-4"
    GPT_35_TURBO = "openai/gpt-3.5-turbo"
    
    # Google models
    GEMINI_PRO = "google/gemini-pro"
    GEMINI_PRO_VISION = "google/gemini-pro-vision"
    
    # Meta models
    LLAMA_3_70B = "meta-llama/llama-3-70b-instruct"
    LLAMA_3_8B = "meta-llama/llama-3-8b-instruct"
    
    # Mistral models
    MIXTRAL_8X7B = "mistralai/mixtral-8x7b-instruct"
    MISTRAL_7B = "mistralai/mistral-7b-instruct"


@dataclass
class TokenUsage:
    """Token usage information"""
    input_tokens: int
    output_tokens: int
    total_tokens: int
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TokenUsage":
        """Create from dictionary"""
        return cls(
            input_tokens=data.get("prompt_tokens", 0),
            output_tokens=data.get("completion_tokens", 0),
            total_tokens=data.get("total_tokens", 0)
        )


@dataclass
class LLMRequest:
    """Request to LLM provider"""
    prompt: str
    model: Optional[str] = None
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    top_p: Optional[float] = None
    frequency_penalty: Optional[float] = None
    presence_penalty: Optional[float] = None
    stop_sequences: List[str] = field(default_factory=list)
    
    # For chat models
    system_prompt: Optional[str] = None
    messages: Optional[List[Dict[str, str]]] = None
    
    # Metadata
    request_id: Optional[str] = None
    user_id: Optional[str] = None
    
    def to_openrouter_format(self) -> Dict[str, Any]:
        """Convert to OpenRouter API format"""
        # Build messages for chat completion
        messages = self.messages or []
        
        if self.system_prompt:
            messages.insert(0, {"role": "system", "content": self.system_prompt})
        
        if self.prompt and not self.messages:
            messages.append({"role": "user", "content": self.prompt})
        
        payload = {
            "messages": messages,
            "stream": False
        }
        
        # Add optional parameters
        if self.model:
            payload["model"] = self.model
        if self.temperature is not None:
            payload["temperature"] = self.temperature
        if self.max_tokens:
            payload["max_tokens"] = self.max_tokens
        if self.top_p:
            payload["top_p"] = self.top_p
        if self.frequency_penalty:
            payload["frequency_penalty"] = self.frequency_penalty
        if self.presence_penalty:
            payload["presence_penalty"] = self.presence_penalty
        if self.stop_sequences:
            payload["stop"] = self.stop_sequences
            
        return payload


@dataclass
class LLMResponse:
    """Response from LLM provider"""
    text: str
    model: str
    usage: TokenUsage
    cost: float
    request_id: Optional[str] = None
    finish_reason: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    
    # Additional metadata
    response_time_ms: Optional[int] = None
    provider: Optional[str] = None
    
    @classmethod
    def from_openrouter_response(cls, response: Dict[str, Any], cost: float = 0.0) -> "LLMResponse":
        """Create from OpenRouter API response"""
        choices = response.get("choices", [])
        text = choices[0]["message"]["content"] if choices else ""
        
        usage_data = response.get("usage", {})
        usage = TokenUsage.from_dict(usage_data)
        
        return cls(
            text=text,
            model=response.get("model", "unknown"),
            usage=usage,
            cost=cost,
            request_id=response.get("id"),
            finish_reason=choices[0].get("finish_reason") if choices else None,
            provider="openrouter"
        )