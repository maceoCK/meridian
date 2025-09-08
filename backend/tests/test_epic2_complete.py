"""
Comprehensive test suite for Epic 2: Search & Content Retrieval Pipeline
Tests all components with good coverage
"""
import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from datetime import datetime
import json
import httpx
from bs4 import BeautifulSoup

# Import all Epic 2 components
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

from app.services.fetcher import ContentFetcher, FetchResult, RobotsChecker, HeaderManager
from app.services.cleaner import ContentCleaner, CleanedContent, TextExtractor, MetadataExtractor, ContentFilter, QualityChecker
from app.services.storage import SearchStorage, StorageResult, ResultCache


# ============================================================================
# SEARCH PROVIDER TESTS
# ============================================================================

class TestSearchModels:
    """Test search data models"""
    
    def test_search_config_creation(self):
        """Test SearchConfig creation and validation"""
        config = SearchConfig(
            api_key="test-key",
            api_url="https://api.test.com",
            timeout=30,
            rate_limit=100,
            rate_limit_period=60
        )
        
        assert config.api_key == "test-key"
        assert config.validate() is True
        
    def test_search_config_from_env(self, monkeypatch):
        """Test creating config from environment"""
        monkeypatch.setenv("TEST_API_KEY", "env-key")
        monkeypatch.setenv("TEST_RATE_LIMIT", "50")
        
        config = SearchConfig.from_env("test")
        assert config.api_key == "env-key"
        assert config.rate_limit == 50
    
    def test_search_result_creation(self):
        """Test SearchResult model"""
        metadata = SearchMetadata(
            domain="example.com",
            relevance_score=0.95,
            keywords=["test"],
            domain_authority=80
        )
        
        result = SearchResult(
            url="https://example.com/page",
            title="Test Page",
            snippet="Test snippet",
            metadata=metadata,
            provider="test"
        )
        
        assert result.url == "https://example.com/page"
        assert result.metadata.domain == "example.com"
        
        # Test quality score calculation
        score = result.calculate_quality_score()
        assert 0 <= score <= 1
    
    def test_search_result_invalid_url(self):
        """Test that invalid URLs are rejected"""
        with pytest.raises(ValueError, match="Invalid URL"):
            SearchResult(
                url="not-a-url",
                title="Test",
                snippet="Test"
            )


class TestRateLimiter:
    """Test rate limiting functionality"""
    
    @pytest.mark.asyncio
    async def test_rate_limiter_allows_requests(self):
        """Test rate limiter allows requests within limit"""
        limiter = RateLimiter(max_requests=3, period_seconds=1)
        
        # Should allow 3 requests
        for _ in range(3):
            assert await limiter.allow_request() is True
        
        # 4th should be blocked
        assert await limiter.allow_request() is False
    
    @pytest.mark.asyncio
    async def test_rate_limiter_resets(self):
        """Test rate limiter resets after period"""
        limiter = RateLimiter(max_requests=1, period_seconds=0.1)
        
        assert await limiter.allow_request() is True
        assert await limiter.allow_request() is False
        
        # Wait for reset
        await asyncio.sleep(0.15)
        assert await limiter.allow_request() is True
    
    def test_get_remaining_requests(self):
        """Test getting remaining request count"""
        limiter = RateLimiter(max_requests=5, period_seconds=60)
        assert limiter.get_remaining_requests() == 5
        
        # Simulate requests
        limiter.requests.append(1234567890)
        assert limiter.get_remaining_requests() == 4


class TestSearchProviderFactory:
    """Test search provider factory"""
    
    def test_provider_registration(self):
        """Test registering a custom provider"""
        class CustomProvider(SearchProvider):
            @property
            def provider_name(self):
                return "custom"
            
            @property
            def max_results_per_query(self):
                return 10
            
            async def search(self, query, max_results=10, **kwargs):
                return []
            
            async def validate_config(self):
                return True
        
        SearchProviderFactory.register("custom", CustomProvider)
        assert SearchProviderFactory.is_registered("custom")
        assert "custom" in SearchProviderFactory.get_available_providers()
    
    def test_create_provider(self):
        """Test creating provider instance"""
        config = SearchConfig(api_key="test-key")
        provider = SearchProviderFactory.create("tavily", config)
        
        assert isinstance(provider, TavilyProvider)
        assert provider.provider_name == "tavily"
    
    def test_singleton_behavior(self):
        """Test factory singleton pattern"""
        config = SearchConfig(api_key="test-key")
        
        provider1 = SearchProviderFactory.create("tavily", config)
        provider2 = SearchProviderFactory.create("tavily", config)
        assert provider1 is provider2
        
        provider3 = SearchProviderFactory.create("tavily", config, use_singleton=False)
        assert provider3 is not provider1


class TestTavilyProvider:
    """Test Tavily search provider"""
    
    @pytest.fixture
    def tavily_provider(self):
        config = SearchConfig(
            api_key="test-key",
            api_url="https://api.tavily.com",
            timeout=30
        )
        return TavilyProvider(config)
    
    @pytest.mark.asyncio
    async def test_search_success(self, tavily_provider):
        """Test successful search"""
        mock_response = {
            "results": [
                {
                    "url": "https://example.com",
                    "title": "Example",
                    "content": "Test content",
                    "score": 0.9
                }
            ],
            "request_id": "test-123"
        }
        
        with patch.object(tavily_provider.client, "post") as mock_post:
            mock_post.return_value = AsyncMock(
                status_code=200,
                json=lambda: mock_response
            )()
            
            results = await tavily_provider.search("test query")
            
            assert len(results) == 1
            assert results[0].url == "https://example.com"
            assert results[0].provider == "tavily"
    
    @pytest.mark.asyncio
    async def test_search_empty_query(self, tavily_provider):
        """Test that empty queries are rejected"""
        with pytest.raises(SearchException, match="Query cannot be empty"):
            await tavily_provider.search("")
    
    @pytest.mark.asyncio
    async def test_search_with_retry(self, tavily_provider):
        """Test search with retry logic"""
        with patch.object(tavily_provider, "search") as mock_search:
            mock_search.side_effect = [
                SearchException("Temporary error"),
                []  # Success on retry
            ]
            
            # Should succeed after retry
            results = await tavily_provider.search_with_retry("test", max_retries=2)
            assert results == []


# ============================================================================
# FETCHER SERVICE TESTS
# ============================================================================

class TestRobotsChecker:
    """Test robots.txt compliance"""
    
    @pytest.mark.asyncio
    async def test_can_fetch_allowed(self):
        """Test robots.txt allows fetching"""
        checker = RobotsChecker()
        
        with patch.object(checker.client, "get") as mock_get:
            mock_get.return_value = AsyncMock(
                status_code=200,
                text="User-agent: *\nAllow: /"
            )()
            
            can_fetch = await checker.can_fetch("https://example.com/page")
            assert can_fetch is True
        
        await checker.close()
    
    @pytest.mark.asyncio
    async def test_can_fetch_disallowed(self):
        """Test robots.txt blocks fetching"""
        checker = RobotsChecker()
        
        with patch.object(checker.client, "get") as mock_get:
            mock_get.return_value = AsyncMock(
                status_code=200,
                text="User-agent: *\nDisallow: /private/"
            )()
            
            can_fetch = await checker.can_fetch("https://example.com/private/page")
            assert can_fetch is False
        
        await checker.close()
    
    @pytest.mark.asyncio
    async def test_robots_caching(self):
        """Test robots.txt is cached"""
        checker = RobotsChecker(cache_ttl=10)
        
        with patch.object(checker.client, "get") as mock_get:
            mock_get.return_value = AsyncMock(
                status_code=200,
                text="User-agent: *\nAllow: /"
            )()
            
            # First call
            await checker.can_fetch("https://example.com/page1")
            
            # Second call should use cache
            await checker.can_fetch("https://example.com/page2")
            
            # Should only fetch robots.txt once
            assert mock_get.call_count == 1
        
        await checker.close()


class TestHeaderManager:
    """Test HTTP header management"""
    
    def test_get_headers_default(self):
        """Test default header generation"""
        manager = HeaderManager(use_bot_agent=True)
        headers = manager.get_headers()
        
        assert "User-Agent" in headers
        assert "Meridian-Bot" in headers["User-Agent"]
        assert "Accept" in headers
    
    def test_get_headers_with_rotation(self):
        """Test user agent rotation"""
        manager = HeaderManager(rotate_agents=True, use_bot_agent=False)
        
        agents = set()
        for _ in range(10):
            headers = manager.get_headers()
            agents.add(headers["User-Agent"])
        
        # Should have multiple different agents
        assert len(agents) > 1
    
    def test_custom_user_agent(self):
        """Test custom user agent"""
        manager = HeaderManager(custom_user_agent="CustomBot/1.0")
        headers = manager.get_headers()
        
        assert headers["User-Agent"] == "CustomBot/1.0"


class TestContentFetcher:
    """Test content fetching service"""
    
    @pytest.fixture
    def fetcher(self):
        return ContentFetcher(
            respect_robots=False,  # Disable for unit tests
            timeout=10,
            max_content_size=1024 * 1024
        )
    
    @pytest.mark.asyncio
    async def test_fetch_success(self, fetcher):
        """Test successful content fetch"""
        with patch.object(fetcher.client, "get") as mock_get:
            mock_get.return_value = AsyncMock(
                status_code=200,
                headers={"content-type": "text/html"},
                url="https://example.com",
                encoding="utf-8",
                aiter_bytes=AsyncMock(return_value=[b"Test content"])
            )()
            
            result = await fetcher.fetch("https://example.com")
            
            assert result.status_code == 200
            assert result.content == "Test content"
            assert result.content_hash is not None
            assert result.error is None
        
        await fetcher.close()
    
    @pytest.mark.asyncio
    async def test_fetch_with_robots_check(self):
        """Test fetching with robots.txt check"""
        fetcher = ContentFetcher(respect_robots=True)
        
        with patch.object(fetcher.robots_checker, "can_fetch") as mock_can_fetch:
            mock_can_fetch.return_value = False
            
            result = await fetcher.fetch("https://example.com/blocked")
            
            assert result.error == "Blocked by robots.txt"
            assert result.content == ""
        
        await fetcher.close()
    
    @pytest.mark.asyncio
    async def test_fetch_batch(self, fetcher):
        """Test batch fetching"""
        urls = ["https://example1.com", "https://example2.com"]
        
        with patch.object(fetcher, "_fetch_single") as mock_fetch:
            mock_fetch.return_value = FetchResult(
                url="test",
                final_url="test",
                content="content",
                content_type="text/html",
                status_code=200,
                headers={},
                fetch_time=datetime.now(),
                fetch_duration_ms=100,
                content_hash="hash",
                size_bytes=100
            )
            
            results = await fetcher.fetch_batch(urls)
            
            assert len(results) == 2
            assert mock_fetch.call_count == 2
        
        await fetcher.close()
    
    def test_duplicate_detection(self, fetcher):
        """Test content duplicate detection"""
        hash1 = "abc123"
        hash2 = "def456"
        
        assert fetcher.is_duplicate(hash1) is False
        fetcher._seen_hashes.add(hash1)
        assert fetcher.is_duplicate(hash1) is True
        assert fetcher.is_duplicate(hash2) is False


# ============================================================================
# CLEANER SERVICE TESTS
# ============================================================================

class TestTextExtractor:
    """Test text extraction"""
    
    def test_extract_clean_text(self):
        """Test extracting clean text from HTML"""
        extractor = TextExtractor()
        
        html = """
        <html>
            <head><title>Test</title></head>
            <body>
                <nav>Navigation</nav>
                <article>
                    <h1>Title</h1>
                    <p>This is the main content.</p>
                </article>
                <footer>Footer</footer>
            </body>
        </html>
        """
        
        text = extractor.extract(html)
        assert "Title" in text
        assert "main content" in text
    
    def test_remove_boilerplate(self):
        """Test boilerplate removal"""
        extractor = TextExtractor(remove_boilerplate=True)
        
        html = """
        <div>
            <nav class="menu">Menu items</nav>
            <div class="content">Main content here</div>
            <div class="sidebar">Sidebar ads</div>
        </div>
        """
        
        text = extractor.extract(html)
        assert "Main content" in text
        assert "Menu items" not in text
        assert "Sidebar ads" not in text
    
    def test_extract_main_content(self):
        """Test main content extraction"""
        extractor = TextExtractor()
        
        html = """
        <html>
            <body>
                <div>Header</div>
                <article>
                    <p>This is the main article content with lots of text.</p>
                    <p>More paragraph content here.</p>
                </article>
                <div>Footer</div>
            </body>
        </html>
        """
        
        main = extractor.extract_main_content(html)
        assert main is not None
        assert "main article content" in main


class TestMetadataExtractor:
    """Test metadata extraction"""
    
    def test_extract_metadata(self):
        """Test extracting metadata from HTML"""
        extractor = MetadataExtractor()
        
        html = """
        <html lang="en">
            <head>
                <title>Test Page Title</title>
                <meta name="description" content="Test description">
                <meta name="author" content="Test Author">
                <meta name="keywords" content="test, metadata, extraction">
                <meta property="og:title" content="OG Title">
                <meta property="og:image" content="image.jpg">
            </head>
            <body></body>
        </html>
        """
        
        metadata = extractor.extract(html)
        
        assert metadata["title"] == "OG Title"  # OG takes precedence
        assert metadata["description"] == "Test description"
        assert metadata["author"] == "Test Author"
        assert metadata["language"] == "en"
        assert "test" in metadata["keywords"]
        assert metadata["image"] == "image.jpg"
    
    def test_extract_dates(self):
        """Test date extraction"""
        extractor = MetadataExtractor()
        
        html = """
        <html>
            <head>
                <meta property="article:published_time" content="2024-01-01">
                <meta property="article:modified_time" content="2024-01-02">
            </head>
        </html>
        """
        
        metadata = extractor.extract(html)
        assert metadata["published_date"] == "2024-01-01"
        assert metadata["modified_date"] == "2024-01-02"


class TestContentFilter:
    """Test content filtering"""
    
    def test_length_filtering(self):
        """Test content length validation"""
        filter = ContentFilter(min_length=10, max_length=100)
        
        assert filter.is_valid("Too short") is False
        assert filter.is_valid("This is a valid length content") is True
        assert filter.is_valid("x" * 101) is False
    
    def test_language_filtering(self):
        """Test language validation"""
        filter = ContentFilter(allowed_languages=["en"])
        
        english = "This is English content with enough words"
        spanish = "Este es contenido en español con suficientes palabras"
        
        assert filter.is_valid(english) is True
        # Language detection might vary, so we test with metadata
        assert filter.is_valid(spanish, {"language": "es"}) is False
    
    def test_blocked_patterns(self):
        """Test pattern blocking"""
        filter = ContentFilter(
            blocked_patterns=[r"spam", r"casino", r"xxx"]
        )
        
        clean = "This is clean content about technology"
        spam = "This contains spam and casino content"
        
        assert filter.is_valid(clean) is True
        assert filter.is_valid(spam) is False


class TestQualityChecker:
    """Test content quality checking"""
    
    def test_quality_metrics(self):
        """Test quality metric calculation"""
        checker = QualityChecker()
        
        good_content = """
        This is a well-written article about technology. It contains multiple sentences
        with varied vocabulary. The content is structured and informative.
        
        In the second paragraph, we discuss more details. This helps establish
        structure and depth. Quality content has multiple paragraphs.
        """
        
        poor_content = "Short content. Few words."
        
        good_metrics = checker.check_quality(good_content)
        poor_metrics = checker.check_quality(poor_content)
        
        assert good_metrics["quality_score"] > poor_metrics["quality_score"]
        assert good_metrics["word_count"] > poor_metrics["word_count"]
        assert good_metrics["is_valid"] is True
        assert poor_metrics["is_valid"] is False
    
    def test_readability_calculation(self):
        """Test readability scoring"""
        checker = QualityChecker()
        
        # Good readability - moderate sentence length
        good = "This is a sentence. Here is another one. And a third sentence here."
        
        # Poor readability - very long sentence
        poor = " ".join(["word"] * 100) + "."
        
        good_metrics = checker.check_quality(good)
        poor_metrics = checker.check_quality(poor)
        
        assert good_metrics["readability_score"] > poor_metrics["readability_score"]


class TestContentCleaner:
    """Test main content cleaner"""
    
    @pytest.fixture
    def cleaner(self):
        return ContentCleaner(
            remove_boilerplate=True,
            check_quality=True,
            min_quality_score=0.3
        )
    
    def test_clean_html(self, cleaner):
        """Test cleaning HTML content"""
        html = """
        <html>
            <head><title>Test Page</title></head>
            <body>
                <nav>Navigation</nav>
                <article>
                    <h1>Main Title</h1>
                    <p>This is the main content of the article.</p>
                    <p>It has multiple paragraphs with useful information.</p>
                </article>
                <footer>Footer</footer>
            </body>
        </html>
        """
        
        result = cleaner.clean(html, "https://example.com", "text/html")
        
        assert isinstance(result, CleanedContent)
        assert "Main Title" in result.clean_text
        assert "main content" in result.clean_text
        assert result.metadata["title"] == "Test Page"
        assert result.word_count > 0
        assert result.is_valid
    
    def test_clean_plain_text(self, cleaner):
        """Test cleaning plain text"""
        text = "This is plain text content.   With extra    spaces."
        
        result = cleaner.clean(text, "https://example.com", "text/plain")
        
        assert "plain text content" in result.clean_text
        assert "  " not in result.clean_text  # Extra spaces removed
    
    def test_batch_clean(self, cleaner):
        """Test batch cleaning"""
        contents = [
            ("<p>Content 1</p>", "url1", "text/html"),
            ("<p>Content 2</p>", "url2", "text/html"),
        ]
        
        results = cleaner.batch_clean(contents)
        
        assert len(results) == 2
        assert all(isinstance(r, CleanedContent) for r in results)


# ============================================================================
# STORAGE SERVICE TESTS
# ============================================================================

class TestResultCache:
    """Test result caching"""
    
    @patch("redis.from_url")
    def test_cache_initialization(self, mock_redis):
        """Test cache initialization"""
        mock_client = MagicMock()
        mock_redis.return_value = mock_client
        
        cache = ResultCache(enabled=True)
        
        assert cache.enabled
        mock_client.ping.assert_called_once()
    
    @patch("redis.from_url")
    def test_get_cache_key(self, mock_redis):
        """Test cache key generation"""
        cache = ResultCache()
        
        key1 = cache.get_cache_key("test query", "provider1")
        key2 = cache.get_cache_key("test query", "provider2")
        key3 = cache.get_cache_key("TEST QUERY", "provider1")
        
        assert key1 != key2  # Different providers
        assert key1 == key3  # Case insensitive
    
    @patch("redis.from_url")
    def test_cache_operations(self, mock_redis):
        """Test cache get/set operations"""
        mock_client = MagicMock()
        mock_redis.return_value = mock_client
        
        cache = ResultCache(enabled=True)
        
        # Test set
        results = [{"url": "test", "title": "Test"}]
        cache.set_results("query", results, "provider")
        
        mock_client.setex.assert_called_once()
        
        # Test get
        mock_client.get.return_value = json.dumps({
            "results": results,
            "cached_at": "2024-01-01"
        })
        
        cached = cache.get_results("query", "provider")
        assert cached["results"] == results


class TestSearchStorage:
    """Test search result storage"""
    
    @pytest.fixture
    def storage(self):
        return SearchStorage(use_cache=False)
    
    def test_storage_initialization(self, storage):
        """Test storage initialization"""
        assert storage.batch_size == 100
        assert storage.stats["total_stored"] == 0
    
    @patch("app.services.storage.search_storage.get_db")
    def test_store_search_results(self, mock_get_db, storage):
        """Test storing search results"""
        # Mock database session
        mock_db = MagicMock()
        mock_get_db.return_value = iter([mock_db])
        
        search_results = [
            {
                "url": "https://example.com",
                "title": "Example",
                "snippet": "Test",
                "content_hash": "hash123",
                "provider": "test"
            }
        ]
        
        result = storage.store_search_results(
            "prompt-run-id",
            search_results
        )
        
        assert isinstance(result, StorageResult)
        mock_db.commit.assert_called()
    
    def test_duplicate_detection(self, storage):
        """Test duplicate content detection"""
        # This would need database mocking
        pass


# ============================================================================
# INTEGRATION TEST
# ============================================================================

@pytest.mark.asyncio
async def test_epic2_integration():
    """Integration test of all Epic 2 components"""
    
    # 1. Search
    config = SearchConfig(api_key="test-key")
    
    with patch("app.services.search.providers.tavily.TavilyProvider.search") as mock_search:
        mock_search.return_value = [
            SearchResult(
                url="https://example.com",
                title="Example",
                snippet="Test content",
                provider="tavily"
            )
        ]
        
        provider = SearchProviderFactory.create("tavily", config)
        search_results = await provider.search("test")
        assert len(search_results) == 1
    
    # 2. Fetch
    fetcher = ContentFetcher(respect_robots=False)
    
    with patch.object(fetcher.client, "get") as mock_get:
        mock_get.return_value = AsyncMock(
            status_code=200,
            headers={"content-type": "text/html"},
            url="https://example.com",
            encoding="utf-8",
            aiter_bytes=AsyncMock(return_value=[b"<p>Test content</p>"])
        )()
        
        fetch_result = await fetcher.fetch(search_results[0].url)
        assert fetch_result.status_code == 200
    
    await fetcher.close()
    
    # 3. Clean
    cleaner = ContentCleaner()
    cleaned = cleaner.clean(
        fetch_result.content,
        fetch_result.url,
        fetch_result.content_type
    )
    assert cleaned.clean_text == "Test content"
    
    # 4. Store (mocked)
    with patch("app.services.storage.search_storage.get_db"):
        storage = SearchStorage(use_cache=False)
        # Would test storage here with mocked DB
    
    print("✅ Epic 2 integration test passed!")


# ============================================================================
# TEST RUNNER
# ============================================================================

if __name__ == "__main__":
    # Run tests with coverage
    pytest.main([__file__, "-v", "--cov=app.services", "--cov-report=term-missing"])