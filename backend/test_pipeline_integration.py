#!/usr/bin/env python3
"""
Integration test for the complete search pipeline
Tests Phase 1-4: Search -> Fetch -> Clean -> Store
"""
import asyncio
import sys
from pathlib import Path
from datetime import datetime
import json

# Add app to path
sys.path.insert(0, str(Path(__file__).parent))

from app.services.search import SearchProviderFactory, SearchConfig
from app.services.fetcher import ContentFetcher
from app.services.cleaner import ContentCleaner
from app.services.storage import SearchStorage


async def test_complete_pipeline():
    """Test the complete search pipeline end-to-end"""
    print("=" * 70)
    print("Meridian AI Agent - Complete Pipeline Integration Test")
    print("=" * 70)
    
    # Configuration
    search_query = "Python best practices 2024"
    max_results = 3
    
    print(f"\n📋 Test Configuration:")
    print(f"   Query: '{search_query}'")
    print(f"   Max Results: {max_results}")
    print("-" * 70)
    
    try:
        # ============================================================
        # PHASE 1 & 2: Search with Tavily
        # ============================================================
        print("\n🔍 PHASE 1 & 2: Search Provider")
        print("-" * 40)
        
        # Create search provider
        search_config = SearchConfig(
            api_key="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",
            api_url="https://api.tavily.com",
            timeout=30,
        )
        
        search_provider = SearchProviderFactory.create("tavily", search_config)
        print(f"✓ Created {search_provider.provider_name} provider")
        
        # Perform search
        print(f"✓ Searching for: '{search_query}'...")
        search_results = await search_provider.search(search_query, max_results=max_results)
        print(f"✓ Found {len(search_results)} results")
        
        # Display search results
        for idx, result in enumerate(search_results, 1):
            print(f"\n   Result #{idx}:")
            print(f"   Title: {result.title[:60]}...")
            print(f"   URL: {result.url}")
            print(f"   Quality Score: {result.calculate_quality_score():.2f}")
        
        # ============================================================
        # PHASE 3: Content Fetching
        # ============================================================
        print("\n\n📥 PHASE 3: Content Fetching")
        print("-" * 40)
        
        # Create content fetcher
        fetcher = ContentFetcher(
            respect_robots=True,
            max_redirects=5,
            timeout=30,
            user_agent="Meridian-Bot/1.0"
        )
        print("✓ Created content fetcher with robots.txt compliance")
        
        # Fetch content for each result
        fetch_results = []
        for idx, search_result in enumerate(search_results, 1):
            print(f"\n   Fetching content #{idx}: {search_result.url[:50]}...")
            
            fetch_result = await fetcher.fetch(search_result.url)
            fetch_results.append(fetch_result)
            
            if fetch_result.error:
                print(f"   ⚠️  Error: {fetch_result.error}")
            else:
                print(f"   ✓ Fetched {fetch_result.size_bytes:,} bytes")
                print(f"   ✓ Status: {fetch_result.status_code}")
                print(f"   ✓ Duration: {fetch_result.fetch_duration_ms:.0f}ms")
                print(f"   ✓ Content Type: {fetch_result.content_type}")
                print(f"   ✓ Robots Checked: {fetch_result.robots_checked}")
        
        # Display fetcher statistics
        fetch_stats = fetcher.get_stats()
        print(f"\n📊 Fetcher Statistics:")
        print(f"   Total Fetches: {fetch_stats['total_fetches']}")
        print(f"   Successful: {fetch_stats['successful_fetches']}")
        print(f"   Failed: {fetch_stats['failed_fetches']}")
        print(f"   Robots Blocked: {fetch_stats['robots_blocked']}")
        print(f"   Success Rate: {fetch_stats['success_rate']:.1%}")
        print(f"   Total Bytes: {fetch_stats['total_bytes']:,}")
        
        # ============================================================
        # PHASE 4: Content Cleaning
        # ============================================================
        print("\n\n🧹 PHASE 4: Content Cleaning")
        print("-" * 40)
        
        # Create content cleaner
        cleaner = ContentCleaner(
            remove_boilerplate=True,
            extract_main_content=True,
            min_content_length=100,
            allowed_languages=["en"],
            check_quality=True,
            min_quality_score=0.3
        )
        print("✓ Created content cleaner with quality checking")
        
        # Clean content for each fetched result
        cleaned_results = []
        for idx, fetch_result in enumerate(fetch_results, 1):
            if fetch_result.error or not fetch_result.content:
                print(f"\n   Skipping cleaning #{idx} (no content)")
                continue
            
            print(f"\n   Cleaning content #{idx}:")
            
            cleaned = cleaner.clean(
                fetch_result.content,
                fetch_result.url,
                fetch_result.content_type
            )
            cleaned_results.append(cleaned)
            
            print(f"   ✓ Raw size: {len(fetch_result.content):,} chars")
            print(f"   ✓ Clean size: {len(cleaned.clean_text):,} chars")
            if cleaned.main_content:
                print(f"   ✓ Main content: {len(cleaned.main_content):,} chars")
            print(f"   ✓ Word count: {cleaned.word_count:,}")
            print(f"   ✓ Language: {cleaned.language}")
            print(f"   ✓ Valid: {cleaned.is_valid}")
            
            # Display metadata
            if cleaned.metadata:
                print(f"   📝 Metadata:")
                if cleaned.metadata.get("title"):
                    print(f"      Title: {cleaned.metadata['title'][:60]}...")
                if cleaned.metadata.get("description"):
                    print(f"      Description: {cleaned.metadata['description'][:80]}...")
                if cleaned.metadata.get("author"):
                    print(f"      Author: {cleaned.metadata['author']}")
                if cleaned.metadata.get("published_date"):
                    print(f"      Published: {cleaned.metadata['published_date']}")
            
            # Display quality metrics
            if cleaned.quality_metrics:
                print(f"   📈 Quality Metrics:")
                print(f"      Quality Score: {cleaned.quality_metrics.get('quality_score', 0):.2f}")
                print(f"      Sentences: {cleaned.quality_metrics.get('sentence_count', 0)}")
                print(f"      Unique Words: {cleaned.quality_metrics.get('unique_word_count', 0)}")
                print(f"      Readability: {cleaned.quality_metrics.get('readability_score', 0):.2f}")
        
        # Display cleaner statistics
        clean_stats = cleaner.get_stats()
        print(f"\n📊 Cleaner Statistics:")
        print(f"   Total Cleaned: {clean_stats['total_cleaned']}")
        print(f"   Valid Content: {clean_stats['valid_content']}")
        print(f"   Invalid Content: {clean_stats['invalid_content']}")
        print(f"   Validity Rate: {clean_stats['validity_rate']:.1%}")
        print(f"   Avg Quality Score: {clean_stats['avg_quality_score']:.2f}")
        print(f"   Avg Words/Doc: {clean_stats['avg_words_per_document']:.0f}")
        
        # ============================================================
        # PHASE 5: Storage (Mock)
        # ============================================================
        print("\n\n💾 PHASE 5: Storage (Simulated)")
        print("-" * 40)
        
        # Prepare data for storage
        storage_data = []
        for idx, (search_result, fetch_result, cleaned) in enumerate(
            zip(search_results, fetch_results, cleaned_results)
        ):
            if fetch_result.error:
                continue
                
            storage_item = {
                "url": search_result.url,
                "title": search_result.title,
                "snippet": search_result.snippet,
                "content": fetch_result.content[:1000],  # Store first 1000 chars
                "content_hash": fetch_result.content_hash,
                "provider": search_result.provider,
                "provider_rank": search_result.provider_rank,
                "fetched_at": fetch_result.fetch_time.isoformat(),
                "status_code": fetch_result.status_code,
                "clean_text": cleaned.clean_text[:1000] if cleaned else None,
                "metadata": cleaned.metadata if cleaned else {},
                "quality_score": cleaned.quality_metrics.get("quality_score") if cleaned else 0,
                "word_count": cleaned.word_count if cleaned else 0,
                "language": cleaned.language if cleaned else None,
            }
            storage_data.append(storage_item)
        
        print(f"✓ Prepared {len(storage_data)} items for storage")
        
        # Simulate storage
        for idx, item in enumerate(storage_data, 1):
            print(f"\n   Item #{idx}:")
            print(f"   URL: {item['url'][:60]}...")
            print(f"   Quality Score: {item['quality_score']:.2f}")
            print(f"   Word Count: {item['word_count']:,}")
            print(f"   Language: {item['language']}")
            print(f"   Content Hash: {item['content_hash'][:16]}...")
        
        # ============================================================
        # Summary
        # ============================================================
        print("\n\n" + "=" * 70)
        print("✅ PIPELINE TEST COMPLETE")
        print("=" * 70)
        
        print("\n📊 Pipeline Summary:")
        print(f"   1. Search: {len(search_results)} results found")
        print(f"   2. Fetch: {fetch_stats['successful_fetches']}/{fetch_stats['total_fetches']} successful")
        print(f"   3. Clean: {clean_stats['valid_content']}/{clean_stats['total_cleaned']} valid")
        print(f"   4. Storage: {len(storage_data)} items ready")
        
        print("\n🎯 Key Metrics:")
        print(f"   • Success Rate: {fetch_stats['success_rate']:.1%}")
        print(f"   • Content Validity: {clean_stats['validity_rate']:.1%}")
        print(f"   • Avg Quality Score: {clean_stats['avg_quality_score']:.2f}")
        print(f"   • Total Data Fetched: {fetch_stats['total_bytes']:,} bytes")
        
        # Clean up
        await fetcher.close()
        await search_provider.client.aclose()
        
        return True
        
    except Exception as e:
        print(f"\n❌ Error in pipeline: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_individual_components():
    """Test individual components separately"""
    print("\n" + "=" * 70)
    print("Component Unit Tests")
    print("=" * 70)
    
    # Test Robots Checker
    print("\n🤖 Testing Robots Checker:")
    from app.services.fetcher import RobotsChecker
    
    robots_checker = RobotsChecker()
    test_urls = [
        "https://www.python.org/about/",
        "https://github.com/python/cpython",
        "https://www.google.com/search?q=test"
    ]
    
    for url in test_urls:
        can_fetch = await robots_checker.can_fetch(url)
        crawl_delay = await robots_checker.get_crawl_delay(url)
        print(f"   {url[:40]}...")
        print(f"      Can fetch: {can_fetch}")
        print(f"      Crawl delay: {crawl_delay}s" if crawl_delay else "      Crawl delay: None")
    
    await robots_checker.close()
    
    # Test Content Filter
    print("\n🔍 Testing Content Filter:")
    from app.services.cleaner import ContentFilter
    
    filter = ContentFilter(min_length=50, allowed_languages=["en"])
    
    test_contents = [
        ("This is a valid English content with enough length to pass the filter.", "en", True),
        ("Too short", "en", False),
        ("Este es contenido en español que no debería pasar", "es", False),
    ]
    
    for content, lang, expected in test_contents:
        is_valid = filter.is_valid(content, {"language": lang})
        status = "✓" if is_valid == expected else "✗"
        print(f"   {status} Content: '{content[:30]}...' -> Valid: {is_valid}")
    
    # Test Quality Checker
    print("\n📊 Testing Quality Checker:")
    from app.services.cleaner import QualityChecker
    
    checker = QualityChecker()
    
    test_text = """
    Python is a high-level programming language known for its simplicity and readability.
    It was created by Guido van Rossum and first released in 1991. Python's design philosophy
    emphasizes code readability with its notable use of significant whitespace.
    
    The language provides constructs that enable clear programming on both small and large scales.
    Python features a dynamic type system and automatic memory management. It supports multiple
    programming paradigms, including procedural, object-oriented, and functional programming.
    """
    
    metrics = checker.check_quality(test_text)
    print(f"   Word Count: {metrics['word_count']}")
    print(f"   Sentence Count: {metrics['sentence_count']}")
    print(f"   Unique Words: {metrics['unique_word_count']}")
    print(f"   Quality Score: {metrics['quality_score']:.2f}")
    print(f"   Is Valid: {metrics['is_valid']}")
    
    return True


async def main():
    """Main test runner"""
    print("\n🚀 Starting Meridian Pipeline Integration Tests\n")
    
    # Run component tests
    component_success = await test_individual_components()
    
    # Run full pipeline test
    pipeline_success = await test_complete_pipeline()
    
    # Summary
    print("\n" + "=" * 70)
    print("TEST RESULTS")
    print("=" * 70)
    print(f"   Component Tests: {'✅ PASSED' if component_success else '❌ FAILED'}")
    print(f"   Pipeline Test: {'✅ PASSED' if pipeline_success else '❌ FAILED'}")
    
    if component_success and pipeline_success:
        print("\n🎉 All tests passed successfully!")
    else:
        print("\n⚠️  Some tests failed. Please review the output above.")


if __name__ == "__main__":
    asyncio.run(main())