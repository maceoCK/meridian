#!/usr/bin/env python3
"""
Epic 3 Preview: Test LLM analysis on real content from Epic 2 pipeline
"""
import asyncio
import sys
import os
from pathlib import Path
from dotenv import load_dotenv
import json

# Add app to path
sys.path.insert(0, str(Path(__file__).parent))

# Load environment variables
load_dotenv()

from app.services.search import SearchProviderFactory, SearchConfig
from app.services.search.providers import TavilyProvider
from app.services.fetcher import ContentFetcher
from app.services.cleaner import ContentCleaner
from app.services.llm import LLMConfig
from app.services.llm.providers.openrouter import OpenRouterProvider
from app.services.llm.models import LLMRequest
from app.services.llm.prompts import InsightExtractionPrompts


async def test_epic3_preview():
    """Test Epic 3 insight extraction on real content"""
    
    print("=" * 70)
    print("Epic 3 Preview: LLM Analysis on Real Content")
    print("=" * 70)
    
    # Step 1: Search for content (Epic 2)
    print("\n🔍 Step 1: Searching for content...")
    search_config = SearchConfig(
        api_key=os.getenv("TAVILY_API_KEY"),
        api_url="https://api.tavily.com"
    )
    
    search_provider = SearchProviderFactory.create("tavily", search_config)
    search_results = await search_provider.search(
        "AI startup funding 2024 trends",
        max_results=2
    )
    print(f"✓ Found {len(search_results)} results")
    
    # Step 2: Fetch content (Epic 2)
    print("\n📥 Step 2: Fetching content...")
    fetcher = ContentFetcher(respect_robots=True)
    urls = [r.url for r in search_results]
    fetch_results = await fetcher.fetch_batch(urls)
    
    successful_fetches = [f for f in fetch_results if not f.error]
    print(f"✓ Fetched {len(successful_fetches)} pages successfully")
    
    # Step 3: Clean content (Epic 2)
    print("\n🧹 Step 3: Cleaning content...")
    cleaner = ContentCleaner(check_quality=True)
    cleaned_content = []
    
    for fetch_result in successful_fetches:
        if fetch_result.content:
            cleaned = cleaner.clean(
                fetch_result.content,
                fetch_result.url,
                fetch_result.content_type
            )
            if cleaned.is_valid:
                cleaned_content.append(cleaned)
    
    print(f"✓ Cleaned {len(cleaned_content)} pages")
    
    if not cleaned_content:
        print("❌ No valid content to analyze")
        return
    
    # Step 4: LLM Analysis (Epic 3 Preview)
    print("\n🤖 Step 4: LLM Analysis (Epic 3 Preview)")
    print("-" * 40)
    
    # Setup LLM
    llm_config = LLMConfig(
        api_key=os.getenv("OPENROUTER_API_KEY"),
        model="anthropic/claude-3-haiku",  # Fast and cheap
        temperature=0.3,  # Lower for structured output
        max_tokens=1000
    )
    
    llm_provider = OpenRouterProvider(llm_config)
    prompts = InsightExtractionPrompts()
    
    # Analyze first piece of content
    content = cleaned_content[0]
    print(f"\nAnalyzing content from: {content.url}")
    print(f"Content length: {content.word_count} words")
    
    # Extract insights
    insight_prompt = prompts.get_prompt(
        "extract_insights",
        content=content.clean_text[:3000]  # Limit for cost
    )
    
    request = LLMRequest(
        prompt=insight_prompt,
        temperature=0.3,
        max_tokens=800
    )
    
    print("\n📝 Extracting insights...")
    response = await llm_provider.complete(request)
    
    try:
        insights = json.loads(response.text)
        print(f"\n✅ Extracted {len(insights)} insights:")
        print("-" * 40)
        
        for i, insight in enumerate(insights[:5], 1):  # Show first 5
            print(f"\n{i}. {insight.get('insight', 'N/A')}")
            print(f"   Type: {insight.get('type', 'N/A')}")
            print(f"   Confidence: {insight.get('confidence', 'N/A')}")
            print(f"   Entities: {', '.join(insight.get('entities', []))}")
            print(f"   Importance: {insight.get('importance', 'N/A')}/10")
    except json.JSONDecodeError:
        print("\n📋 Raw insights:")
        print(response.text[:500])
    
    # Show metrics
    print("\n\n📊 Analysis Metrics:")
    print(f"   Tokens used: {response.usage.total_tokens}")
    print(f"   Cost: ${response.cost:.4f}")
    print(f"   Response time: {response.response_time_ms}ms")
    
    # Test entity extraction
    print("\n\n🏢 Entity Extraction Test")
    print("-" * 40)
    
    from app.services.llm.prompts import AnalysisPrompts
    analysis_prompts = AnalysisPrompts()
    
    entity_prompt = analysis_prompts.get_prompt(
        "extract_entities",
        text=content.clean_text[:1500]
    )
    
    request = LLMRequest(
        prompt=entity_prompt,
        temperature=0.2,
        max_tokens=300
    )
    
    print("Extracting entities...")
    response = await llm_provider.complete(request)
    
    try:
        entities = json.loads(response.text)
        print("\n✅ Extracted entities:")
        for entity_type, values in entities.items():
            if values:
                print(f"   {entity_type}: {', '.join(values[:3])}")
    except:
        print(f"\nRaw entity response: {response.text[:300]}")
    
    print(f"\n   Cost: ${response.cost:.4f}")
    
    # Total cost
    total_cost = llm_provider.get_metrics()["total_cost"]
    print(f"\n💰 Total LLM cost for this test: ${total_cost:.4f}")
    
    # Cleanup
    await fetcher.close()
    await search_provider.client.aclose()
    await llm_provider.close()
    
    print("\n" + "=" * 70)
    print("✨ Epic 3 Preview Complete!")
    print("The full pipeline (Epic 2 + Epic 3) is working!")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(test_epic3_preview())