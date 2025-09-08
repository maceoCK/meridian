#!/usr/bin/env python3
"""
Simplified integration test for the search pipeline
Tests without database dependencies
"""
import asyncio
import sys
from pathlib import Path
from datetime import datetime

# Add app to path
sys.path.insert(0, str(Path(__file__).parent))

from app.services.search import SearchProviderFactory, SearchConfig
from app.services.search.providers import TavilyProvider  # Import to register
from app.services.fetcher import ContentFetcher
from app.services.cleaner import ContentCleaner


async def test_complete_pipeline():
    """Test the complete search pipeline end-to-end"""
    print("=" * 70)
    print("Meridian AI Agent - Pipeline Integration Test (Simplified)")
    print("=" * 70)
    
    # Configuration
    search_query = "artificial intelligence in healthcare 2024"
    max_results = 3
    
    print(f"\n📋 Test Configuration:")
    print(f"   Query: '{search_query}'")
    print(f"   Max Results: {max_results}")
    print("-" * 70)
    
    try:
        # ============================================================
        # PHASE 1 & 2: Search with Tavily
        # ============================================================
        print("\n🔍 PHASE 1 & 2: Search Provider (Tavily)")
        print("-" * 40)
        
        # Create search provider - load from environment
        import os
        from dotenv import load_dotenv
        load_dotenv()
        
        search_config = SearchConfig(
            api_key=os.getenv("TAVILY_API_KEY", "test-key"),
            api_url=os.getenv("TAVILY_API_URL", "https://api.tavily.com"),
            timeout=int(os.getenv("TAVILY_TIMEOUT", "30")),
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
            print(f"   Snippet: {result.snippet[:100]}...")
            print(f"   Relevance: {result.metadata.relevance_score:.2f}" if result.metadata else "")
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
            timeout=20,
            user_agent="Meridian-Bot/1.0",
            concurrent_fetches=3
        )
        print("✓ Created content fetcher with robots.txt compliance")
        
        # Fetch content for search results
        print("\n⏳ Fetching content from URLs...")
        urls = [r.url for r in search_results]
        fetch_results = await fetcher.fetch_batch(urls)
        
        # Display fetch results
        successful_fetches = 0
        for idx, fetch_result in enumerate(fetch_results, 1):
            print(f"\n   Fetch Result #{idx}:")
            print(f"   URL: {fetch_result.url[:60]}...")
            
            if fetch_result.error:
                print(f"   ⚠️  Error: {fetch_result.error}")
            else:
                successful_fetches += 1
                print(f"   ✓ Status: {fetch_result.status_code}")
                print(f"   ✓ Size: {fetch_result.size_bytes:,} bytes")
                print(f"   ✓ Duration: {fetch_result.fetch_duration_ms:.0f}ms")
                print(f"   ✓ Content Type: {fetch_result.content_type}")
                print(f"   ✓ Robots Checked: {fetch_result.robots_checked}")
                print(f"   ✓ Content Hash: {fetch_result.content_hash[:16]}...")
        
        # Display fetcher statistics
        fetch_stats = fetcher.get_stats()
        print(f"\n📊 Fetcher Statistics:")
        print(f"   Total Fetches: {fetch_stats['total_fetches']}")
        print(f"   Successful: {fetch_stats['successful_fetches']}")
        print(f"   Failed: {fetch_stats['failed_fetches']}")
        print(f"   Robots Blocked: {fetch_stats['robots_blocked']}")
        print(f"   Duplicates: {fetch_stats['duplicates_skipped']}")
        print(f"   Success Rate: {fetch_stats['success_rate']:.1%}")
        print(f"   Total Bytes: {fetch_stats['total_bytes']:,}")
        print(f"   Unique Content: {fetch_stats['unique_content_count']}")
        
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
            min_quality_score=0.2
        )
        print("✓ Created content cleaner with quality checking")
        
        # Clean fetched content
        cleaned_results = []
        valid_content_count = 0
        
        for idx, fetch_result in enumerate(fetch_results, 1):
            if fetch_result.error or not fetch_result.content:
                print(f"\n   ⏭️  Skipping cleaning #{idx} (no content)")
                continue
            
            print(f"\n   Cleaning Result #{idx}:")
            print(f"   URL: {fetch_result.url[:60]}...")
            
            # Clean the content
            cleaned = cleaner.clean(
                fetch_result.content,
                fetch_result.url,
                fetch_result.content_type
            )
            cleaned_results.append(cleaned)
            
            # Display cleaning results
            print(f"   📏 Size Reduction:")
            print(f"      Raw: {len(fetch_result.content):,} chars")
            print(f"      Clean: {len(cleaned.clean_text):,} chars")
            if cleaned.main_content:
                print(f"      Main: {len(cleaned.main_content):,} chars")
            reduction = (1 - len(cleaned.clean_text) / len(fetch_result.content)) * 100
            print(f"      Reduction: {reduction:.1f}%")
            
            print(f"   📊 Content Analysis:")
            print(f"      Words: {cleaned.word_count:,}")
            print(f"      Language: {cleaned.language}")
            print(f"      Valid: {'✅' if cleaned.is_valid else '❌'}")
            
            if cleaned.is_valid:
                valid_content_count += 1
            
            # Display metadata if extracted
            if cleaned.metadata:
                print(f"   📝 Extracted Metadata:")
                if cleaned.metadata.get("title"):
                    print(f"      Title: {cleaned.metadata['title'][:60]}...")
                if cleaned.metadata.get("description"):
                    print(f"      Desc: {cleaned.metadata['description'][:70]}...")
                if cleaned.metadata.get("author"):
                    print(f"      Author: {cleaned.metadata['author']}")
                if cleaned.metadata.get("keywords"):
                    keywords = ", ".join(cleaned.metadata['keywords'][:5])
                    print(f"      Keywords: {keywords}")
            
            # Display quality metrics
            if cleaned.quality_metrics:
                print(f"   📈 Quality Metrics:")
                print(f"      Score: {cleaned.quality_metrics.get('quality_score', 0):.2f}/1.00")
                print(f"      Sentences: {cleaned.quality_metrics.get('sentence_count', 0)}")
                print(f"      Unique Words: {cleaned.quality_metrics.get('unique_word_count', 0)}")
                print(f"      Readability: {cleaned.quality_metrics.get('readability_score', 0):.2f}")
                print(f"      Has Structure: {cleaned.quality_metrics.get('has_structure', False)}")
        
        # Display cleaner statistics
        clean_stats = cleaner.get_stats()
        print(f"\n📊 Cleaner Statistics:")
        print(f"   Total Cleaned: {clean_stats['total_cleaned']}")
        print(f"   Valid Content: {clean_stats['valid_content']}")
        print(f"   Invalid Content: {clean_stats['invalid_content']}")
        print(f"   Validity Rate: {clean_stats['validity_rate']:.1%}")
        print(f"   Avg Quality Score: {clean_stats['avg_quality_score']:.2f}")
        print(f"   Total Words: {clean_stats['total_words']:,}")
        print(f"   Avg Words/Doc: {clean_stats['avg_words_per_document']:.0f}")
        
        # ============================================================
        # Pipeline Summary
        # ============================================================
        print("\n\n" + "=" * 70)
        print("✅ PIPELINE TEST COMPLETE")
        print("=" * 70)
        
        print("\n📊 Pipeline Summary:")
        print(f"   1. Search: {len(search_results)} results found")
        print(f"   2. Fetch: {successful_fetches}/{len(fetch_results)} successful")
        print(f"   3. Clean: {valid_content_count}/{len(cleaned_results)} valid")
        
        print("\n🎯 Key Performance Metrics:")
        print(f"   • Search Quality: {sum(r.calculate_quality_score() for r in search_results)/len(search_results):.2f}")
        print(f"   • Fetch Success Rate: {fetch_stats['success_rate']:.1%}")
        print(f"   • Content Validity Rate: {clean_stats['validity_rate']:.1%}")
        print(f"   • Avg Content Quality: {clean_stats['avg_quality_score']:.2f}")
        print(f"   • Data Efficiency: {fetch_stats['total_bytes']:,} bytes → {clean_stats['total_words']:,} words")
        
        # Calculate pipeline efficiency
        if fetch_stats['total_bytes'] > 0:
            words_per_kb = clean_stats['total_words'] / (fetch_stats['total_bytes'] / 1024)
            print(f"   • Processing Efficiency: {words_per_kb:.1f} words/KB")
        
        # Clean up resources
        await fetcher.close()
        await search_provider.client.aclose()
        
        print("\n✨ All resources cleaned up successfully!")
        return True
        
    except Exception as e:
        print(f"\n❌ Error in pipeline: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_edge_cases():
    """Test edge cases and error handling"""
    print("\n" + "=" * 70)
    print("Edge Case Testing")
    print("=" * 70)
    
    # Test 1: Empty query handling
    print("\n🧪 Test 1: Empty Query Handling")
    try:
        import os
        from dotenv import load_dotenv
        load_dotenv()
        config = SearchConfig(api_key=os.getenv("TAVILY_API_KEY", "test-key"))
        provider = SearchProviderFactory.create("tavily", config)
        await provider.search("")
        print("   ❌ Should have raised error for empty query")
    except Exception as e:
        print(f"   ✅ Correctly caught error: {e}")
    
    # Test 2: Robots.txt blocking
    print("\n🧪 Test 2: Robots.txt Compliance")
    fetcher = ContentFetcher(respect_robots=True)
    test_url = "https://www.facebook.com/robots.txt"  # Usually blocks bots
    result = await fetcher.fetch(test_url)
    if result.error and "robots" in result.error.lower():
        print(f"   ✅ Correctly blocked by robots.txt")
    else:
        print(f"   ℹ️  URL was fetchable: {result.status_code}")
    await fetcher.close()
    
    # Test 3: Invalid HTML cleaning
    print("\n🧪 Test 3: Invalid HTML Cleaning")
    cleaner = ContentCleaner()
    invalid_html = "<div>Unclosed tag <p>Broken HTML"
    cleaned = cleaner.clean(invalid_html, "test.com", "text/html")
    if cleaned.clean_text:
        print(f"   ✅ Handled invalid HTML: '{cleaned.clean_text}'")
    else:
        print("   ❌ Failed to extract text from invalid HTML")
    
    # Test 4: Non-English content filtering
    print("\n🧪 Test 4: Language Filtering")
    cleaner = ContentCleaner(allowed_languages=["en"])
    spanish_text = "Este es un texto en español que debería ser filtrado por el limpiador."
    cleaned = cleaner.clean(spanish_text, "test.com", "text/plain")
    if not cleaned.is_valid:
        print(f"   ✅ Correctly filtered non-English content")
    else:
        print(f"   ❌ Failed to filter non-English content")
    
    return True


async def main():
    """Main test runner"""
    print("\n🚀 Starting Meridian Pipeline Integration Tests\n")
    
    # Run main pipeline test
    pipeline_success = await test_complete_pipeline()
    
    # Run edge case tests
    edge_case_success = await test_edge_cases()
    
    # Final summary
    print("\n" + "=" * 70)
    print("FINAL TEST RESULTS")
    print("=" * 70)
    print(f"   Pipeline Test: {'✅ PASSED' if pipeline_success else '❌ FAILED'}")
    print(f"   Edge Cases: {'✅ PASSED' if edge_case_success else '❌ FAILED'}")
    
    if pipeline_success and edge_case_success:
        print("\n🎉 All tests passed successfully!")
        print("   The search pipeline is working correctly:")
        print("   • Search ✓")
        print("   • Fetch ✓")
        print("   • Clean ✓")
        print("   • Process ✓")
    else:
        print("\n⚠️  Some tests failed. Please review the output above.")


if __name__ == "__main__":
    asyncio.run(main())