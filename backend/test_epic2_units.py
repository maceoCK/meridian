#!/usr/bin/env python3
"""
Unit tests for Epic 2 components without database dependencies
Tests search providers, fetcher, and cleaner services
"""
import pytest
import asyncio
import json
import sys
from pathlib import Path
from datetime import datetime
from unittest.mock import Mock, AsyncMock, MagicMock, patch
from bs4 import BeautifulSoup
import httpx

# Add app to path
sys.path.insert(0, str(Path(__file__).parent))

# Import modules to test
from app.services.search import (
    SearchProvider, SearchConfig, SearchResult, SearchMetadata,
    SearchProviderFactory, SearchException, RateLimitError, ProviderNotFoundError
)
from app.services.search.rate_limiter import RateLimiter
from app.services.search.providers import TavilyProvider
from app.services.fetcher import ContentFetcher, FetchResult, RobotsChecker, HeaderManager
from app.services.cleaner import (
    ContentCleaner, CleanedContent, TextExtractor, MetadataExtractor,
    ContentFilter, QualityChecker
)


class TestSearchProviders:
    """Test search provider components"""
    
    def test_search_result_model(self):
        """Test SearchResult data model"""
        result = SearchResult(
            title="Test Title",
            url="https://example.com",
            snippet="Test snippet content",
            content="Full test content",
            metadata=SearchMetadata(
                domain="example.com",
                relevance_score=0.95,
                published_date=datetime.fromisoformat("2024-01-01")
            )
        )
        
        assert result.title == "Test Title"
        assert result.url == "https://example.com"
        assert result.snippet == "Test snippet content"
        assert result.metadata.relevance_score == 0.95
        
        # Test quality score calculation
        quality_score = result.calculate_quality_score()
        assert 0 <= quality_score <= 1
        assert quality_score > 0.5  # Should be high with good metadata
        
        # Test dict conversion
        result_dict = result.to_dict()
        assert result_dict["title"] == "Test Title"
        assert result_dict["url"] == "https://example.com"
        assert "metadata" in result_dict
    
    def test_search_config(self):
        """Test SearchConfig model"""
        config = SearchConfig(
            api_key="test-key",
            api_url="https://api.example.com",
            timeout=30,
            rate_limit=10,
            cost_per_request=0.001
        )
        
        assert config.api_key == "test-key"
        assert config.timeout == 30
        assert config.rate_limit == 10
        
        # Test validation
        config.validate()  # Should not raise
        
        # Test invalid config
        invalid_config = SearchConfig(api_key="", api_url="")
        with pytest.raises(ValueError):
            invalid_config.validate()
    
    def test_rate_limiter(self):
        """Test RateLimiter implementation"""
        limiter = RateLimiter(rate=5, per_seconds=1.0)
        
        # Should allow initial requests
        for _ in range(5):
            assert limiter.check()
            limiter.consume()
        
        # Should block after limit
        assert not limiter.check()
        
        # Test wait time calculation
        wait_time = limiter.get_wait_time()
        assert wait_time > 0
        assert wait_time <= 1.0
    
    def test_provider_factory_registration(self):
        """Test provider factory registration"""
        # Clear any existing registrations
        SearchProviderFactory._providers.clear()
        SearchProviderFactory._instances.clear()
        
        # Register a mock provider
        class MockProvider(SearchProvider):
            @property
            def provider_name(self) -> str:
                return "mock"
            
            async def _perform_search(self, query: str, **kwargs):
                return []
        
        SearchProviderFactory.register("mock", MockProvider)
        assert SearchProviderFactory.is_registered("mock")
        assert "mock" in SearchProviderFactory.get_available_providers()
        
        # Create instance
        config = SearchConfig(api_key="test")
        provider = SearchProviderFactory.create("mock", config)
        assert isinstance(provider, MockProvider)
        
        # Test singleton behavior
        provider2 = SearchProviderFactory.create("mock", config)
        assert provider is provider2
    
    @pytest.mark.asyncio
    async def test_tavily_provider_search(self):
        """Test Tavily provider search functionality"""
        config = SearchConfig(
            api_key="test-key",
            api_url="https://api.tavily.com"
        )
        
        # Register Tavily provider
        from app.services.search.providers import TavilyProvider
        SearchProviderFactory.register("tavily", TavilyProvider)
        
        provider = TavilyProvider(config)
        
        # Mock the HTTP client
        with patch.object(provider, 'client') as mock_client:
            mock_response = AsyncMock()
            mock_response.json.return_value = {
                "results": [
                    {
                        "title": "AI in Healthcare",
                        "url": "https://example.com/ai",
                        "content": "Full content about AI",
                        "snippet": "AI is transforming healthcare...",
                        "score": 0.95,
                        "published_date": "2024-01-01"
                    }
                ]
            }
            mock_response.raise_for_status = AsyncMock()
            mock_client.post.return_value = mock_response
            
            # Perform search
            results = await provider.search("AI healthcare", max_results=5)
            
            assert len(results) == 1
            assert results[0].title == "AI in Healthcare"
            assert results[0].url == "https://example.com/ai"
            assert results[0].metadata.relevance_score == 0.95
            
            # Verify API call
            mock_client.post.assert_called_once()
            call_args = mock_client.post.call_args
            assert "search" in call_args[0][0]
    
    @pytest.mark.asyncio
    async def test_provider_error_handling(self):
        """Test provider error handling"""
        config = SearchConfig(api_key="test-key")
        provider = TavilyProvider(config)
        
        with patch.object(provider, 'client') as mock_client:
            # Test network error
            mock_client.post.side_effect = httpx.ConnectError("Connection failed")
            
            with pytest.raises(SearchException):
                await provider.search("test query")
            
            # Test rate limit error
            mock_response = AsyncMock()
            mock_response.status_code = 429
            mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
                "Rate limited", request=Mock(), response=mock_response
            )
            mock_client.post.return_value = mock_response
            
            with pytest.raises(RateLimitError):
                await provider.search("test query")


class TestFetcherService:
    """Test content fetcher components"""
    
    def test_fetch_result_model(self):
        """Test FetchResult data model"""
        result = FetchResult(
            url="https://example.com",
            content="<html><body>Test</body></html>",
            status_code=200,
            content_type="text/html",
            size_bytes=100,
            fetch_duration_ms=250,
            robots_checked=True,
            content_hash="abc123"
        )
        
        assert result.url == "https://example.com"
        assert result.status_code == 200
        assert result.error is None
        assert result.robots_checked
        
        # Test error result
        error_result = FetchResult(
            url="https://example.com",
            error="Connection timeout"
        )
        assert error_result.error == "Connection timeout"
        assert error_result.content is None
    
    def test_header_manager(self):
        """Test HeaderManager functionality"""
        manager = HeaderManager(user_agent="TestBot/1.0")
        
        headers = manager.get_headers()
        assert headers["User-Agent"] == "TestBot/1.0"
        assert "Accept" in headers
        assert "Accept-Language" in headers
        
        # Test user agent rotation
        manager = HeaderManager(rotate_user_agents=True)
        headers1 = manager.get_headers()
        headers2 = manager.get_headers()
        # User agents should be from the pool
        assert headers1["User-Agent"] in HeaderManager.USER_AGENTS
    
    @pytest.mark.asyncio
    async def test_robots_checker(self):
        """Test RobotsChecker functionality"""
        checker = RobotsChecker(user_agent="TestBot")
        
        # Mock the fetch method
        with patch.object(checker, '_fetch_robots_txt') as mock_fetch:
            mock_fetch.return_value = """
User-agent: *
Disallow: /private/
Allow: /public/

User-agent: TestBot
Disallow: /bot-blocked/
"""
            
            # Test allowed URL
            allowed = await checker.can_fetch("https://example.com/public/page")
            assert allowed
            
            # Test blocked URL for our bot
            blocked = await checker.can_fetch("https://example.com/bot-blocked/page")
            assert not blocked
            
            # Test caching
            await checker.can_fetch("https://example.com/another")
            # Should only fetch once due to caching
            mock_fetch.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_content_fetcher(self):
        """Test ContentFetcher main functionality"""
        fetcher = ContentFetcher(
            respect_robots=True,
            max_redirects=3,
            timeout=10
        )
        
        # Mock the client
        with patch.object(fetcher, 'client') as mock_client:
            mock_response = AsyncMock()
            mock_response.text = "<html><body>Test content</body></html>"
            mock_response.status_code = 200
            mock_response.headers = {"content-type": "text/html"}
            mock_response.content = b"Test content"
            mock_client.get.return_value = mock_response
            
            # Mock robots checker
            with patch.object(fetcher.robots_checker, 'can_fetch', return_value=True):
                result = await fetcher.fetch("https://example.com")
                
                assert result.status_code == 200
                assert "Test content" in result.content
                assert result.content_type == "text/html"
                assert result.robots_checked
                assert result.error is None
        
        await fetcher.close()
    
    @pytest.mark.asyncio
    async def test_fetcher_batch_processing(self):
        """Test batch fetching functionality"""
        fetcher = ContentFetcher(concurrent_fetches=2)
        
        urls = [
            "https://example1.com",
            "https://example2.com",
            "https://example3.com"
        ]
        
        with patch.object(fetcher, 'fetch') as mock_fetch:
            mock_fetch.side_effect = [
                FetchResult(url=urls[0], content="Content 1", status_code=200),
                FetchResult(url=urls[1], error="Failed"),
                FetchResult(url=urls[2], content="Content 3", status_code=200)
            ]
            
            results = await fetcher.fetch_batch(urls)
            
            assert len(results) == 3
            assert results[0].content == "Content 1"
            assert results[1].error == "Failed"
            assert results[2].content == "Content 3"
            
            # Check stats
            stats = fetcher.get_stats()
            assert stats["total_fetches"] == 3
            assert stats["successful_fetches"] == 2
            assert stats["failed_fetches"] == 1
        
        await fetcher.close()


class TestCleanerService:
    """Test content cleaner components"""
    
    def test_text_extractor(self):
        """Test TextExtractor functionality"""
        extractor = TextExtractor()
        
        # Test HTML extraction
        html = """
        <html>
            <head><title>Test Page</title></head>
            <body>
                <h1>Main Title</h1>
                <p>This is a paragraph with <strong>bold text</strong>.</p>
                <script>console.log('ignored');</script>
                <style>body { color: red; }</style>
            </body>
        </html>
        """
        
        text = extractor.extract_text(html, "text/html")
        assert "Main Title" in text
        assert "This is a paragraph" in text
        assert "bold text" in text
        assert "console.log" not in text  # Script removed
        assert "color: red" not in text  # Style removed
        
        # Test plain text extraction
        plain_text = "This is plain text content."
        result = extractor.extract_text(plain_text, "text/plain")
        assert result == plain_text
    
    def test_metadata_extractor(self):
        """Test MetadataExtractor functionality"""
        extractor = MetadataExtractor()
        
        html = """
        <html>
            <head>
                <title>Test Article Title</title>
                <meta name="description" content="Test description">
                <meta name="keywords" content="test, keywords, extraction">
                <meta name="author" content="Test Author">
                <meta property="article:published_time" content="2024-01-01">
            </head>
            <body>
                <h1>Main Heading</h1>
                <h2>Subheading 1</h2>
                <h2>Subheading 2</h2>
            </body>
        </html>
        """
        
        soup = BeautifulSoup(html, 'html.parser')
        metadata = extractor.extract_metadata(soup, "https://example.com")
        
        assert metadata["title"] == "Test Article Title"
        assert metadata["description"] == "Test description"
        assert metadata["author"] == "Test Author"
        assert "test" in metadata["keywords"]
        assert "keywords" in metadata["keywords"]
        assert len(metadata["headings"]) == 3
    
    def test_content_filter(self):
        """Test ContentFilter functionality"""
        filter = ContentFilter(
            min_length=50,
            allowed_languages=["en"],
            remove_boilerplate=True
        )
        
        # Test length filtering
        short_text = "Too short"
        assert not filter.is_valid(short_text)
        
        # Test valid content
        valid_text = "This is a much longer piece of text that should pass the minimum length requirement for content filtering."
        assert filter.is_valid(valid_text)
        
        # Test boilerplate detection
        boilerplate = "Cookie Settings | Privacy Policy | Terms of Service | Contact Us"
        cleaned = filter.remove_boilerplate(boilerplate)
        assert len(cleaned) < len(boilerplate)
    
    def test_quality_checker(self):
        """Test QualityChecker functionality"""
        checker = QualityChecker(min_quality_score=0.3)
        
        # Test high quality content
        good_content = """
        Artificial intelligence is revolutionizing healthcare through multiple applications.
        Machine learning algorithms can now detect diseases earlier than traditional methods.
        This technology enables personalized treatment plans based on patient data.
        The implications for preventive medicine are particularly significant.
        """
        
        quality_score = checker.calculate_quality_score(good_content)
        assert quality_score > 0.5
        assert checker.is_quality_content(good_content)
        
        metrics = checker.get_quality_metrics(good_content)
        assert metrics["sentence_count"] == 4
        assert metrics["word_count"] > 30
        assert metrics["unique_word_count"] > 20
        
        # Test low quality content
        bad_content = "Test test test. Test test. Test."
        quality_score = checker.calculate_quality_score(bad_content)
        assert quality_score < 0.3
    
    def test_content_cleaner_integration(self):
        """Test ContentCleaner full pipeline"""
        cleaner = ContentCleaner(
            remove_boilerplate=True,
            extract_main_content=True,
            min_content_length=50,
            check_quality=True,
            min_quality_score=0.3
        )
        
        html = """
        <html>
            <head><title>AI in Healthcare Article</title></head>
            <body>
                <nav>Navigation menu here</nav>
                <main>
                    <h1>How AI is Transforming Healthcare</h1>
                    <p>Artificial intelligence is making significant strides in healthcare,
                    from diagnostic imaging to drug discovery. Machine learning algorithms
                    can analyze medical images with remarkable accuracy.</p>
                    <p>These technologies are enabling earlier disease detection and more
                    personalized treatment plans for patients worldwide.</p>
                </main>
                <footer>Copyright 2024 | Privacy Policy</footer>
            </body>
        </html>
        """
        
        cleaned = cleaner.clean(html, "https://example.com/article", "text/html")
        
        assert cleaned.is_valid
        assert "AI is Transforming Healthcare" in cleaned.clean_text
        assert "machine learning" in cleaned.clean_text.lower()
        assert "Navigation menu" not in cleaned.clean_text
        assert "Copyright 2024" not in cleaned.clean_text
        assert cleaned.word_count > 20
        assert cleaned.language == "en"
        assert cleaned.quality_metrics["quality_score"] > 0.3


class TestIntegration:
    """Integration tests for the complete pipeline"""
    
    @pytest.mark.asyncio
    async def test_search_to_clean_pipeline(self):
        """Test complete pipeline from search to cleaning"""
        # Setup components
        search_config = SearchConfig(api_key="test-key")
        search_provider = TavilyProvider(search_config)
        fetcher = ContentFetcher(respect_robots=False)  # Disable for testing
        cleaner = ContentCleaner()
        
        # Mock search results
        with patch.object(search_provider, '_perform_search') as mock_search:
            mock_search.return_value = [
                SearchResult(
                    title="Test Article",
                    url="https://example.com/article",
                    snippet="Test snippet",
                    content="Full content"
                )
            ]
            
            # Mock fetch results
            with patch.object(fetcher, 'fetch') as mock_fetch:
                mock_fetch.return_value = FetchResult(
                    url="https://example.com/article",
                    content="<html><body><h1>Test Article</h1><p>Article content here.</p></body></html>",
                    status_code=200,
                    content_type="text/html"
                )
                
                # Run pipeline
                search_results = await search_provider.search("test query")
                fetch_result = await fetcher.fetch(search_results[0].url)
                cleaned = cleaner.clean(
                    fetch_result.content,
                    fetch_result.url,
                    fetch_result.content_type
                )
                
                # Verify pipeline output
                assert len(search_results) == 1
                assert fetch_result.status_code == 200
                assert cleaned.is_valid
                assert "Test Article" in cleaned.clean_text
                assert cleaned.word_count > 0
        
        await fetcher.close()


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v", "--tb=short"])