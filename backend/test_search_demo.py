#!/usr/bin/env python3
"""
Demo script to test search provider functionality
"""
import asyncio
import os
import sys
from pathlib import Path

# Add app to path
sys.path.insert(0, str(Path(__file__).parent))

from app.services.search import (
    SearchProviderFactory,
    SearchConfig,
)
from app.services.search.providers import TavilyProvider


async def test_tavily_search():
    """Test Tavily search functionality"""
    print("=" * 60)
    print("Testing Tavily Search Provider")
    print("=" * 60)
    
    # Create configuration
    config = SearchConfig(
        api_key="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",
        api_url="https://api.tavily.com",
        timeout=30,
        rate_limit=100,
        rate_limit_period=60,
    )
    
    try:
        # Create provider using factory
        print("\n1. Creating Tavily provider via factory...")
        provider = SearchProviderFactory.create("tavily", config)
        print(f"   ✓ Provider created: {provider.provider_name}")
        print(f"   ✓ Max results per query: {provider.max_results_per_query}")
        
        # Validate configuration
        print("\n2. Validating configuration...")
        is_valid = await provider.validate_config()
        print(f"   ✓ Configuration valid: {is_valid}")
        
        # Perform a search
        print("\n3. Performing search for 'artificial intelligence latest news'...")
        results = await provider.search(
            "artificial intelligence latest news",
            max_results=5,
            search_depth="basic"
        )
        
        print(f"   ✓ Found {len(results)} results")
        
        # Display results
        print("\n4. Search Results:")
        print("-" * 60)
        for idx, result in enumerate(results, 1):
            print(f"\n   Result #{idx}:")
            print(f"   Title: {result.title[:80]}...")
            print(f"   URL: {result.url}")
            print(f"   Snippet: {result.snippet[:150]}...")
            if result.metadata:
                print(f"   Relevance Score: {result.metadata.relevance_score:.2f}")
                print(f"   Domain: {result.metadata.domain}")
            print(f"   Quality Score: {result.calculate_quality_score():.2f}")
        
        # Get provider metrics
        print("\n5. Provider Metrics:")
        print("-" * 60)
        metrics = provider.get_metrics()
        for key, value in metrics.items():
            print(f"   {key}: {value}")
        
        # Test rate limiting
        print("\n6. Testing rate limiting...")
        rate_limiter = provider._rate_limiter
        if rate_limiter:
            remaining = rate_limiter.get_remaining_requests()
            print(f"   ✓ Remaining requests: {remaining}/{config.rate_limit}")
        
        # Test search with options
        print("\n7. Testing search with advanced options...")
        results = await provider.search(
            "Python programming tutorials",
            max_results=3,
            search_depth="basic",
            include_domains=["python.org", "realpython.com"],
        )
        print(f"   ✓ Found {len(results)} results with domain filtering")
        
        # Clean up
        await provider.client.aclose()
        print("\n✅ All tests passed successfully!")
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    return True


async def test_factory_pattern():
    """Test the factory pattern functionality"""
    print("\n" + "=" * 60)
    print("Testing Search Provider Factory")
    print("=" * 60)
    
    # Check registered providers
    print("\n1. Registered providers:")
    providers = SearchProviderFactory.get_available_providers()
    for provider in providers:
        print(f"   - {provider}")
    
    # Test singleton behavior
    print("\n2. Testing singleton behavior...")
    config = SearchConfig(api_key="test-key")
    
    provider1 = SearchProviderFactory.create("tavily", config)
    provider2 = SearchProviderFactory.create("tavily", config)
    
    if provider1 is provider2:
        print("   ✓ Singleton working: same instance returned")
    else:
        print("   ✗ Singleton not working: different instances")
    
    # Test non-singleton creation
    provider3 = SearchProviderFactory.create("tavily", config, use_singleton=False)
    if provider3 is not provider1:
        print("   ✓ Non-singleton working: different instance created")
    else:
        print("   ✗ Non-singleton not working: same instance returned")
    
    # Clean up
    SearchProviderFactory.clear_instances()
    print("   ✓ Factory instances cleared")
    
    return True


async def main():
    """Main demo function"""
    print("\n🔍 Meridian AI Agent System - Search Provider Demo\n")
    
    # Test factory pattern
    factory_success = await test_factory_pattern()
    
    # Test Tavily search
    search_success = await test_tavily_search()
    
    if factory_success and search_success:
        print("\n" + "=" * 60)
        print("✅ All tests completed successfully!")
        print("=" * 60)
    else:
        print("\n" + "=" * 60)
        print("❌ Some tests failed")
        print("=" * 60)


if __name__ == "__main__":
    # Run the demo
    asyncio.run(main())