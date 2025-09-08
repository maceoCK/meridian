"""
Tests for search provider functionality
"""
import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime
import httpx

from app.services.search import (
    SearchProvider,
    SearchConfig,
    SearchResult,
    SearchMetadata,
    SearchProviderFactory,
    SearchException,
    ProviderNotFoundError,
    RateLimitError,
)
from app.services.search.providers import TavilyProvider
from app.services.search.rate_limiter import RateLimiter


class TestSearchConfig:
    """Test SearchConfig model"""
    
    def test_config_creation(self):
        """Test creating a search configuration"""
        config = SearchConfig(
            api_key="test-key",
            api_url="https://api.test.com",
            timeout=30,
            max_retries=3,
            rate_limit=100,
            rate_limit_period=60,
        )
        
        assert config.api_key == "test-key"
        assert config.api_url == "https://api.test.com"
        assert config.timeout == 30
        assert config.max_retries == 3
        assert config.rate_limit == 100
        assert config.rate_limit_period == 60
    
    def test_config_from_env(self, monkeypatch):
        """Test creating config from environment variables"""
        monkeypatch.setenv("TAVILY_API_KEY", "env-key")
        monkeypatch.setenv("TAVILY_API_URL", "https://env.api.com")
        monkeypatch.setenv("TAVILY_TIMEOUT", "45")
        monkeypatch.setenv("TAVILY_RATE_LIMIT", "50")
        
        config = SearchConfig.from_env("tavily")
        
        assert config.api_key == "env-key"
        assert config.api_url == "https://env.api.com"
        assert config.timeout == 45
        assert config.rate_limit == 50
    
    def test_config_validation(self):
        """Test configuration validation"""
        # Valid config
        config = SearchConfig(api_key="test-key", timeout=30)
        assert config.validate() is True
        
        # Missing API key
        config = SearchConfig(api_key=None)
        with pytest.raises(ValueError, match="API key is required"):
            config.validate()
        
        # Invalid timeout
        config = SearchConfig(api_key="test", timeout=-1)
        with pytest.raises(ValueError, match="Timeout must be positive"):
            config.validate()


class TestSearchResult:
    """Test SearchResult model"""
    
    def test_result_creation(self):
        """Test creating a search result"""
        metadata = SearchMetadata(
            domain="example.com",
            relevance_score=0.95,
            keywords=["test", "search"],
        )
        
        result = SearchResult(
            url="https://example.com/page",
            title="Test Page",
            snippet="This is a test page",
            metadata=metadata,
            provider="test-provider",
            provider_rank=1,
        )
        
        assert result.url == "https://example.com/page"
        assert result.title == "Test Page"
        assert result.snippet == "This is a test page"
        assert result.metadata.domain == "example.com"
        assert result.provider == "test-provider"
    
    def test_invalid_url(self):
        """Test that invalid URLs raise an error"""
        with pytest.raises(ValueError, match="Invalid URL"):
            SearchResult(
                url="not-a-url",
                title="Test",
                snippet="Test snippet",
            )
    
    def test_quality_score_calculation(self):
        """Test quality score calculation"""
        # High quality result
        result = SearchResult(
            url="https://example.com",
            title="A comprehensive title for testing",
            snippet="This is a detailed snippet with lots of information about the topic",
            content="Full content with over 100 characters of text that provides detailed information about the search topic and includes relevant keywords and information.",
            metadata=SearchMetadata(
                domain="example.com",
                domain_authority=80,
                relevance_score=0.9,
            ),
        )
        
        score = result.calculate_quality_score()
        assert score > 0.7  # Should be high quality
        
        # Low quality result
        low_result = SearchResult(
            url="https://example.com",
            title="Short",
            snippet="Brief",
        )
        
        low_score = low_result.calculate_quality_score()
        assert low_score < 0.3  # Should be low quality


class TestRateLimiter:
    """Test rate limiting functionality"""
    
    @pytest.mark.asyncio
    async def test_rate_limiting(self):
        """Test that rate limiter enforces limits"""
        limiter = RateLimiter(max_requests=3, period_seconds=1)
        
        # First 3 requests should succeed
        for _ in range(3):
            assert await limiter.allow_request() is True
        
        # 4th request should fail
        assert await limiter.allow_request() is False
        
        # Wait for period to expire
        await asyncio.sleep(1.1)
        
        # Should allow request again
        assert await limiter.allow_request() is True
    
    @pytest.mark.asyncio
    async def test_wait_if_needed(self):
        """Test waiting for rate limit"""
        limiter = RateLimiter(max_requests=1, period_seconds=0.5)
        
        # First request succeeds immediately
        await limiter.wait_if_needed()
        assert await limiter.allow_request() is True
        
        # Second request should wait
        start = asyncio.get_event_loop().time()
        await limiter.wait_if_needed()
        elapsed = asyncio.get_event_loop().time() - start
        
        assert elapsed >= 0.4  # Should have waited
    
    def test_remaining_requests(self):
        """Test getting remaining requests"""
        limiter = RateLimiter(max_requests=5, period_seconds=60)
        
        assert limiter.get_remaining_requests() == 5
        
        # Simulate some requests
        limiter.requests.append(1234567890)
        limiter.requests.append(1234567891)
        
        assert limiter.get_remaining_requests() == 3


class TestSearchProviderFactory:
    """Test the search provider factory"""
    
    def test_provider_registration(self):
        """Test registering a provider"""
        # Create a mock provider class
        class MockProvider(SearchProvider):
            @property
            def provider_name(self):
                return "mock"
            
            @property
            def max_results_per_query(self):
                return 10
            
            async def search(self, query, max_results=10, **kwargs):
                return []
            
            async def validate_config(self):
                return True
        
        # Register the provider
        SearchProviderFactory.register("mock", MockProvider)
        
        assert SearchProviderFactory.is_registered("mock")
        assert "mock" in SearchProviderFactory.get_available_providers()
    
    def test_create_provider(self):
        """Test creating a provider instance"""
        config = SearchConfig(api_key="test-key")
        
        # Tavily should be auto-registered
        provider = SearchProviderFactory.create("tavily", config)
        
        assert isinstance(provider, TavilyProvider)
        assert provider.provider_name == "tavily"
    
    def test_provider_not_found(self):
        """Test error when provider not found"""
        config = SearchConfig(api_key="test-key")
        
        with pytest.raises(ProviderNotFoundError, match="Provider 'unknown' not found"):
            SearchProviderFactory.create("unknown", config)
    
    def test_singleton_behavior(self):
        """Test that factory returns same instance by default"""
        config = SearchConfig(api_key="test-key")
        
        provider1 = SearchProviderFactory.create("tavily", config)
        provider2 = SearchProviderFactory.create("tavily", config)
        
        assert provider1 is provider2  # Same instance
        
        # With singleton disabled
        provider3 = SearchProviderFactory.create("tavily", config, use_singleton=False)
        assert provider3 is not provider1  # Different instance


class TestTavilyProvider:
    """Test Tavily search provider implementation"""
    
    @pytest.fixture
    def tavily_config(self):
        """Create a test configuration for Tavily"""
        return SearchConfig(
            api_key="test-tavily-key",
            api_url="https://api.tavily.com",
            timeout=30,
            rate_limit=100,
            rate_limit_period=60,
        )
    
    @pytest.fixture
    def tavily_provider(self, tavily_config):
        """Create a Tavily provider instance"""
        return TavilyProvider(tavily_config)
    
    def test_provider_properties(self, tavily_provider):
        """Test Tavily provider properties"""
        assert tavily_provider.provider_name == "tavily"
        assert tavily_provider.max_results_per_query == 20
    
    @pytest.mark.asyncio
    async def test_search_success(self, tavily_provider):
        """Test successful search with mocked response"""
        mock_response = {
            "results": [
                {
                    "url": "https://example.com/1",
                    "title": "Example Page 1",
                    "content": "This is the first example page content",
                    "score": 0.95,
                },
                {
                    "url": "https://example.com/2",
                    "title": "Example Page 2",
                    "content": "This is the second example page content",
                    "score": 0.85,
                },
            ],
            "request_id": "test-request-123",
        }
        
        with patch.object(tavily_provider.client, "post") as mock_post:
            mock_post.return_value = AsyncMock(
                status_code=200,
                json=lambda: mock_response,
            )()
            
            results = await tavily_provider.search("test query", max_results=2)
            
            assert len(results) == 2
            assert results[0].url == "https://example.com/1"
            assert results[0].title == "Example Page 1"
            assert results[0].metadata.relevance_score == 0.95
            assert results[0].provider == "tavily"
            assert results[0].provider_rank == 1
    
    @pytest.mark.asyncio
    async def test_search_with_options(self, tavily_provider):
        """Test search with various options"""
        with patch.object(tavily_provider.client, "post") as mock_post:
            mock_post.return_value = AsyncMock(
                status_code=200,
                json=lambda: {"results": []},
            )()
            
            await tavily_provider.search(
                "test query",
                max_results=5,
                search_depth="advanced",
                include_domains=["example.com"],
                exclude_domains=["spam.com"],
                include_answer=True,
            )
            
            # Check that options were passed correctly
            call_args = mock_post.call_args
            payload = call_args.kwargs["json"]
            
            assert payload["query"] == "test query"
            assert payload["max_results"] == 5
            assert payload["search_depth"] == "advanced"
            assert payload["include_domains"] == ["example.com"]
            assert payload["exclude_domains"] == ["spam.com"]
            assert payload["include_answer"] is True
    
    @pytest.mark.asyncio
    async def test_search_error_handling(self, tavily_provider):
        """Test error handling in search"""
        # Test API error
        with patch.object(tavily_provider.client, "post") as mock_post:
            mock_post.return_value = AsyncMock(
                status_code=401,
                json=lambda: {"error": "Invalid API key"},
                text="Unauthorized",
            )()
            
            with pytest.raises(SearchException, match="Invalid API key"):
                await tavily_provider.search("test query")
        
        # Test timeout
        with patch.object(tavily_provider.client, "post") as mock_post:
            mock_post.side_effect = httpx.TimeoutException("Request timed out")
            
            with pytest.raises(SearchException, match="timed out"):
                await tavily_provider.search("test query")
    
    @pytest.mark.asyncio
    async def test_empty_query(self, tavily_provider):
        """Test that empty queries are rejected"""
        with pytest.raises(SearchException, match="Query cannot be empty"):
            await tavily_provider.search("")
        
        with pytest.raises(SearchException, match="Query cannot be empty"):
            await tavily_provider.search("   ")
    
    @pytest.mark.asyncio
    async def test_max_results_limit(self, tavily_provider):
        """Test that max results is limited to provider maximum"""
        with patch.object(tavily_provider.client, "post") as mock_post:
            mock_post.return_value = AsyncMock(
                status_code=200,
                json=lambda: {"results": []},
            )()
            
            await tavily_provider.search("test", max_results=50)
            
            # Should be limited to 20
            call_args = mock_post.call_args
            payload = call_args.kwargs["json"]
            assert payload["max_results"] == 20
    
    def test_cost_calculation(self, tavily_provider):
        """Test cost calculation for searches"""
        assert tavily_provider._calculate_cost("basic") == 0.001
        assert tavily_provider._calculate_cost("advanced") == 0.005
    
    @pytest.mark.asyncio
    async def test_metrics_tracking(self, tavily_provider):
        """Test that metrics are tracked correctly"""
        with patch.object(tavily_provider.client, "post") as mock_post:
            mock_post.return_value = AsyncMock(
                status_code=200,
                json=lambda: {"results": []},
            )()
            
            # Perform a search
            await tavily_provider.search("test")
            
            metrics = tavily_provider.get_metrics()
            assert metrics["total_requests"] == 1
            assert metrics["successful_requests"] == 1
            assert metrics["failed_requests"] == 0
            assert metrics["total_cost"] == 0.001  # Basic search cost


@pytest.mark.asyncio
async def test_integration_with_real_tavily():
    """
    Integration test with real Tavily API.
    Skip this test if no API key is available.
    """
    import os
    
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key or api_key == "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":
        pytest.skip("Skipping real Tavily API test (no valid API key)")
    
    config = SearchConfig(
        api_key=api_key,
        api_url="https://api.tavily.com",
        timeout=30,
    )
    
    provider = TavilyProvider(config)
    
    # Test actual search
    results = await provider.search("Python programming", max_results=3)
    
    assert len(results) > 0
    assert all(isinstance(r, SearchResult) for r in results)
    assert all(r.url.startswith("http") for r in results)
    
    # Test validation
    is_valid = await provider.validate_config()
    assert is_valid is True
    
    # Clean up
    await provider.client.aclose()