"""
OpenRouter LLM provider implementation
Provides access to multiple LLM models through a unified API
"""

import httpx
import json
import logging
import asyncio
from typing import Optional, Dict, Any, List, AsyncGenerator
from datetime import datetime

from ..base import LLMProvider, LLMConfig
from ..models import LLMRequest, LLMResponse, TokenUsage, LLMModel
from ..exceptions import (
    LLMException, RateLimitError, TokenLimitError,
    AuthenticationError, ModelNotAvailableError, InvalidRequestError
)

logger = logging.getLogger(__name__)


# Model pricing (per 1k tokens) - Updated as of 2024
MODEL_PRICING = {
    # Anthropic
    "anthropic/claude-3-opus": {"input": 0.015, "output": 0.075},
    "anthropic/claude-3-sonnet": {"input": 0.003, "output": 0.015},
    "anthropic/claude-3-haiku": {"input": 0.00025, "output": 0.00125},
    "anthropic/claude-2.1": {"input": 0.008, "output": 0.024},
    
    # OpenAI
    "openai/gpt-4-turbo": {"input": 0.01, "output": 0.03},
    "openai/gpt-4": {"input": 0.03, "output": 0.06},
    "openai/gpt-3.5-turbo": {"input": 0.0005, "output": 0.0015},
    
    # Google
    "google/gemini-pro": {"input": 0.000125, "output": 0.000375},
    
    # Meta Llama
    "meta-llama/llama-3-70b-instruct": {"input": 0.0008, "output": 0.0008},
    "meta-llama/llama-3-8b-instruct": {"input": 0.0001, "output": 0.0001},
    
    # Mistral
    "mistralai/mixtral-8x7b-instruct": {"input": 0.0006, "output": 0.0006},
    "mistralai/mistral-7b-instruct": {"input": 0.0001, "output": 0.0001},
}


class OpenRouterProvider(LLMProvider):
    """OpenRouter implementation for accessing multiple LLM models"""
    
    def _setup_client(self):
        """Setup HTTP client for OpenRouter API"""
        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(self.config.timeout),
            headers={
                "Authorization": f"Bearer {self.config.api_key}",
                "HTTP-Referer": self.config.site_url,
                "X-Title": self.config.app_name,
                "Content-Type": "application/json"
            }
        )
        
        # Update pricing if model is known
        if self.config.model in MODEL_PRICING:
            pricing = MODEL_PRICING[self.config.model]
            self.config.cost_per_1k_input_tokens = pricing["input"]
            self.config.cost_per_1k_output_tokens = pricing["output"]
    
    async def complete(self, request: LLMRequest) -> LLMResponse:
        """
        Send completion request to OpenRouter
        
        Args:
            request: LLM request with prompt and parameters
            
        Returns:
            LLMResponse with generated text and metadata
        """
        # Use config model if not specified in request
        if not request.model:
            request.model = self.config.model
        
        # Apply config defaults
        if request.temperature is None:
            request.temperature = self.config.temperature
        if request.max_tokens is None:
            request.max_tokens = self.config.max_tokens
        
        # Convert to OpenRouter format
        payload = request.to_openrouter_format()
        
        # Track metrics
        self.total_requests += 1
        start_time = datetime.now()
        
        try:
            # Make API request with retries
            response = await self._make_request_with_retry(payload)
            
            # Parse response
            llm_response = LLMResponse.from_openrouter_response(response)
            
            # Calculate cost
            llm_response.cost = self.calculate_cost(llm_response.usage)
            
            # Update metrics
            self.total_tokens_used += llm_response.usage.total_tokens
            self.total_cost += llm_response.cost
            
            # Add response time
            response_time = (datetime.now() - start_time).total_seconds() * 1000
            llm_response.response_time_ms = int(response_time)
            
            logger.info(
                f"OpenRouter completion successful: "
                f"model={request.model}, "
                f"tokens={llm_response.usage.total_tokens}, "
                f"cost=${llm_response.cost:.4f}, "
                f"time={response_time:.0f}ms"
            )
            
            return llm_response
            
        except Exception as e:
            self.errors += 1
            logger.error(f"OpenRouter completion failed: {e}")
            raise
    
    async def complete_streaming(
        self, 
        request: LLMRequest
    ) -> AsyncGenerator[str, None]:
        """
        Stream completion response from OpenRouter
        
        Args:
            request: LLM request with prompt and parameters
            
        Yields:
            Chunks of generated text
        """
        # Use config model if not specified
        if not request.model:
            request.model = self.config.model
        
        # Apply config defaults
        if request.temperature is None:
            request.temperature = self.config.temperature
        if request.max_tokens is None:
            request.max_tokens = self.config.max_tokens
        
        # Convert to OpenRouter format
        payload = request.to_openrouter_format()
        payload["stream"] = True  # Enable streaming
        
        # Track metrics
        self.total_requests += 1
        
        try:
            async with self.client.stream(
                "POST",
                f"{self.config.api_url}/chat/completions",
                json=payload
            ) as response:
                response.raise_for_status()
                
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data = line[6:]  # Remove "data: " prefix
                        
                        if data == "[DONE]":
                            break
                        
                        try:
                            chunk = json.loads(data)
                            choices = chunk.get("choices", [])
                            if choices and choices[0].get("delta", {}).get("content"):
                                yield choices[0]["delta"]["content"]
                        except json.JSONDecodeError:
                            continue
                            
        except httpx.HTTPStatusError as e:
            self.errors += 1
            await self._handle_http_error(e)
        except Exception as e:
            self.errors += 1
            logger.error(f"OpenRouter streaming failed: {e}")
            raise LLMException(f"Streaming failed: {e}")
    
    async def _make_request_with_retry(
        self, 
        payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Make API request with retry logic
        
        Args:
            payload: Request payload
            
        Returns:
            API response dictionary
        """
        last_error = None
        
        for attempt in range(self.config.max_retries):
            try:
                response = await self.client.post(
                    f"{self.config.api_url}/chat/completions",
                    json=payload
                )
                response.raise_for_status()
                return response.json()
                
            except httpx.HTTPStatusError as e:
                last_error = e
                
                # Handle specific HTTP errors
                if e.response.status_code == 429:
                    # Rate limit - wait and retry
                    retry_after = int(e.response.headers.get("Retry-After", 5))
                    logger.warning(f"Rate limited, waiting {retry_after}s")
                    await asyncio.sleep(retry_after)
                    continue
                    
                elif e.response.status_code == 401:
                    raise AuthenticationError("Invalid API key")
                    
                elif e.response.status_code == 400:
                    error_data = e.response.json()
                    error_msg = error_data.get("error", {}).get("message", str(e))
                    raise InvalidRequestError(f"Invalid request: {error_msg}")
                    
                elif e.response.status_code == 404:
                    raise ModelNotAvailableError(f"Model not available: {payload.get('model')}")
                    
                else:
                    # Other errors - retry with exponential backoff
                    wait_time = 2 ** attempt
                    logger.warning(f"Request failed (attempt {attempt + 1}), waiting {wait_time}s")
                    await asyncio.sleep(wait_time)
                    
            except Exception as e:
                last_error = e
                wait_time = 2 ** attempt
                logger.warning(f"Request error (attempt {attempt + 1}): {e}, waiting {wait_time}s")
                await asyncio.sleep(wait_time)
        
        # All retries exhausted
        raise LLMException(f"Max retries exceeded: {last_error}")
    
    async def _handle_http_error(self, error: httpx.HTTPStatusError):
        """Handle HTTP errors from OpenRouter"""
        status = error.response.status_code
        
        try:
            error_data = error.response.json()
            error_message = error_data.get("error", {}).get("message", str(error))
        except:
            error_message = str(error)
        
        if status == 429:
            retry_after = int(error.response.headers.get("Retry-After", 60))
            raise RateLimitError(f"Rate limit exceeded: {error_message}", retry_after)
        elif status == 401:
            raise AuthenticationError(f"Authentication failed: {error_message}")
        elif status == 400:
            if "token" in error_message.lower():
                raise TokenLimitError(f"Token limit exceeded: {error_message}")
            raise InvalidRequestError(f"Invalid request: {error_message}")
        elif status == 404:
            raise ModelNotAvailableError(f"Model not available: {error_message}")
        else:
            raise LLMException(f"API error ({status}): {error_message}")
    
    async def get_available_models(self) -> List[Dict[str, Any]]:
        """
        Get list of available models from OpenRouter
        
        Returns:
            List of model information dictionaries
        """
        try:
            response = await self.client.get(f"{self.config.api_url}/models")
            response.raise_for_status()
            data = response.json()
            return data.get("data", [])
        except Exception as e:
            logger.error(f"Failed to fetch models: {e}")
            return []
    
    async def close(self):
        """Close the HTTP client"""
        await self.client.aclose()
    
    def __del__(self):
        """Cleanup on deletion"""
        try:
            asyncio.create_task(self.close())
        except:
            pass