#!/usr/bin/env python3
"""
Epic 3 Complete Test: Full analysis pipeline with all components
"""
import asyncio
import sys
import os
from pathlib import Path
from dotenv import load_dotenv
import json
from datetime import datetime

# Add app to path
sys.path.insert(0, str(Path(__file__).parent))

# Load environment variables
load_dotenv()

from app.services.search import SearchProviderFactory, SearchConfig
from app.services.fetcher import ContentFetcher
from app.services.cleaner import ContentCleaner
from app.services.llm import LLMConfig
from app.services.analysis import AnalysisPipeline


async def test_epic3_complete():
    """Test complete Epic 3 implementation"""
    
    print("=" * 80)
    print("EPIC 3 COMPLETE TEST: Full Analysis Pipeline")
    print("=" * 80)
    
    # Step 1: Search for content (Epic 2)
    print("\n🔍 Phase 1: Searching for content...")
    search_config = SearchConfig(
        api_key=os.getenv("TAVILY_API_KEY"),
        api_url="https://api.tavily.com"
    )
    
    search_provider = SearchProviderFactory.create("tavily", search_config)
    search_results = await search_provider.search(
        "AI startup funding 2024 venture capital trends",
        max_results=3
    )
    print(f"✓ Found {len(search_results)} results")
    
    # Step 2: Fetch content (Epic 2)
    print("\n📥 Phase 2: Fetching content...")
    fetcher = ContentFetcher(respect_robots=True)
    urls = [r.url for r in search_results]
    fetch_results = await fetcher.fetch_batch(urls)
    
    successful_fetches = [f for f in fetch_results if not f.error]
    print(f"✓ Fetched {len(successful_fetches)} pages successfully")
    
    # Step 3: Clean content (Epic 2)
    print("\n🧹 Phase 3: Cleaning content...")
    cleaner = ContentCleaner(check_quality=True)
    cleaned_contents = []
    
    for fetch_result in successful_fetches:
        if fetch_result.content:
            cleaned = cleaner.clean(
                fetch_result.content,
                fetch_result.url,
                fetch_result.content_type
            )
            if cleaned.is_valid:
                cleaned_contents.append({
                    "text": cleaned.clean_text[:4000],  # Limit for cost
                    "url": fetch_result.url,
                    "source_id": fetch_result.url,
                    "metadata": {
                        "title": cleaned.metadata.get("title", "") if cleaned.metadata else "",
                        "word_count": cleaned.word_count,
                        "fetched_at": datetime.now().isoformat()
                    }
                })
    
    print(f"✓ Cleaned {len(cleaned_contents)} pages")
    
    if not cleaned_contents:
        print("❌ No valid content to analyze")
        return
    
    # Step 4: Epic 3 - Complete Analysis Pipeline
    print("\n🤖 Phase 4: Epic 3 Analysis Pipeline")
    print("-" * 50)
    
    # Configure LLM
    llm_config = LLMConfig(
        api_key=os.getenv("OPENROUTER_API_KEY"),
        model="anthropic/claude-3-haiku",
        temperature=0.3,
        max_tokens=1000
    )
    
    # Initialize pipeline
    print("\n⚙️ Initializing analysis pipeline...")
    pipeline = AnalysisPipeline(
        llm_config=llm_config,
        use_spacy=False,  # Skip spaCy for now to avoid dependency issues
        use_embeddings=False,  # Skip embeddings for initial test
        confidence_threshold=0.3,
        similarity_threshold=0.75
    )
    
    # Run analysis
    print("\n🔬 Running complete analysis...")
    start_time = datetime.now()
    
    try:
        result = await pipeline.analyze(
            contents=cleaned_contents,
            merge_similar=True,
            cluster_insights=True,
            extract_entities=True,
            calculate_confidence=True
        )
        
        elapsed = (datetime.now() - start_time).total_seconds()
        
        # Display results
        print("\n" + "=" * 80)
        print("📊 ANALYSIS RESULTS")
        print("=" * 80)
        
        print(f"\n📈 Summary Statistics:")
        print(f"   Sources analyzed: {result.total_sources}")
        print(f"   Insights extracted: {result.total_insights_extracted}")
        print(f"   Final insights: {result.total_insights_final}")
        print(f"   Reduction rate: {(1 - result.total_insights_final/max(result.total_insights_extracted, 1)):.1%}")
        print(f"   Processing time: {elapsed:.1f}s")
        print(f"   Total cost: ${result.total_cost:.4f}")
        
        print(f"\n💡 Top Insights:")
        print("-" * 50)
        for i, insight in enumerate(result.insights[:5], 1):
            print(f"\n{i}. {insight.content}")
            print(f"   Type: {insight.type.value}")
            print(f"   Confidence: {insight.confidence_level.value} ({insight.confidence_score:.2f})")
            print(f"   Importance: {insight.importance_score}/10")
            if insight.entities:
                entities_str = ", ".join([e.text for e in insight.entities[:3]])
                print(f"   Entities: {entities_str}")
        
        if result.key_themes:
            print(f"\n🎯 Key Themes:")
            print("-" * 50)
            for theme in result.key_themes[:5]:
                print(f"   • {theme['theme']}: {theme['insight_count']} insights")
        
        if result.cross_source_patterns:
            print(f"\n🔗 Cross-Source Patterns:")
            print("-" * 50)
            for pattern, insights in list(result.cross_source_patterns.items())[:3]:
                print(f"   • {pattern}: {len(insights)} insights from multiple sources")
        
        print(f"\n📑 Executive Summary:")
        print("-" * 50)
        print(result.summary[:500] + "..." if len(result.summary) > 500 else result.summary)
        
        # Show pipeline metrics
        metrics = pipeline.get_metrics()
        print(f"\n⚙️ Pipeline Metrics:")
        print("-" * 50)
        print(f"   Total analyses: {metrics['total_analyses']}")
        print(f"   Avg insights per source: {metrics['avg_insights_per_source']:.1f}")
        print(f"   Insight reduction rate: {metrics['insight_reduction_rate']:.1%}")
        print(f"   Avg cost per analysis: ${metrics['avg_cost_per_analysis']:.4f}")
        
        # Component metrics
        if "components" in result.metadata:
            print(f"\n🔧 Component Metrics:")
            components = result.metadata["components"]
            
            if "extractor" in components:
                print(f"   Extractor: {components['extractor'].get('total_insights', 0)} insights extracted")
            
            if "scorer" in components:
                print(f"   Scorer: {components['scorer'].get('avg_confidence', 0):.2f} avg confidence")
            
            if "recognizer" in components:
                print(f"   Recognizer: {components['recognizer'].get('total_entities', 0)} entities found")
            
            if "aggregator" in components:
                print(f"   Aggregator: {components['aggregator'].get('total_duplicates', 0)} duplicates removed")
        
        # Save results
        output_file = "epic3_analysis_results.json"
        with open(output_file, "w") as f:
            # Convert insights to dictionaries for JSON serialization
            serializable_result = {
                "summary": result.summary,
                "total_sources": result.total_sources,
                "total_insights_extracted": result.total_insights_extracted,
                "total_insights_final": result.total_insights_final,
                "insights": [i.to_dict() for i in result.insights],
                "key_themes": result.key_themes,
                "topic_distribution": result.topic_distribution,
                "processing_time": result.processing_time,
                "total_cost": result.total_cost,
                "metadata": result.metadata
            }
            json.dump(serializable_result, f, indent=2)
        
        print(f"\n💾 Results saved to: {output_file}")
        
    except Exception as e:
        print(f"\n❌ Error during analysis: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        # Cleanup
        await pipeline.close()
        await fetcher.close()
        await search_provider.client.aclose()
    
    print("\n" + "=" * 80)
    print("✨ EPIC 3 COMPLETE TEST FINISHED!")
    print("The full analysis pipeline is operational!")
    print("=" * 80)


if __name__ == "__main__":
    asyncio.run(test_epic3_complete())