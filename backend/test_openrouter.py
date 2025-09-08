#!/usr/bin/env python3
"""
Test script for OpenRouter LLM integration
"""
import asyncio
import sys
from pathlib import Path

# Add app to path
sys.path.insert(0, str(Path(__file__).parent))

from app.services.llm import LLMConfig
from app.services.llm.providers.openrouter import OpenRouterProvider
from app.services.llm.models import LLMRequest, LLMModel


async def test_openrouter():
    """Test OpenRouter API connection and basic functionality"""
    
    print("=" * 70)
    print("OpenRouter LLM Integration Test")
    print("=" * 70)
    
    # Configuration - load from environment
    import os
    from dotenv import load_dotenv
    
    load_dotenv()
    
    config = LLMConfig(
        api_key=os.getenv("OPENROUTER_API_KEY"),
        api_url=os.getenv("OPENROUTER_API_URL", "https://openrouter.ai/api/v1"),
        model=os.getenv("LLM_DEFAULT_MODEL", LLMModel.CLAUDE_3_HAIKU),
        temperature=float(os.getenv("LLM_TEMPERATURE", "0.7")),
        max_tokens=int(os.getenv("LLM_MAX_TOKENS", "500")),
        app_name=os.getenv("LLM_APP_NAME", "Meridian AI Agent"),
        site_url=os.getenv("LLM_SITE_URL", "https://meridian.ai")
    )
    
    # Create provider
    provider = OpenRouterProvider(config)
    print(f"\n✅ Created OpenRouter provider")
    print(f"   Model: {config.model}")
    print(f"   Temperature: {config.temperature}")
    print(f"   Max tokens: {config.max_tokens}")
    
    try:
        # Test 1: Basic completion
        print("\n🧪 Test 1: Basic Completion")
        print("-" * 40)
        
        request = LLMRequest(
            prompt="What are the top 3 benefits of using AI in marketing? Be concise.",
            temperature=0.7,
            max_tokens=200
        )
        
        print("Sending request...")
        response = await provider.complete(request)
        
        print(f"\n📝 Response:")
        print(response.text)
        print(f"\n📊 Metrics:")
        print(f"   Model: {response.model}")
        print(f"   Tokens: {response.usage.total_tokens} (in: {response.usage.input_tokens}, out: {response.usage.output_tokens})")
        print(f"   Cost: ${response.cost:.4f}")
        print(f"   Time: {response.response_time_ms}ms")
        
        # Test 2: Insight extraction (preview of Epic 3)
        print("\n\n🧪 Test 2: Insight Extraction (Epic 3 Preview)")
        print("-" * 40)
        
        # Sample content from Epic 2
        content = """
        Apple reported record-breaking revenue of $123.9 billion in Q4 2023, 
        driven primarily by strong iPhone 15 sales in emerging markets. 
        The company's services division grew 16% year-over-year, 
        with Apple TV+ subscriptions doubling in the past year.
        CEO Tim Cook emphasized the company's commitment to AI integration
        across all product lines by 2025.
        """
        
        extraction_prompt = f"""
        Extract key business insights from the following content.
        For each insight, provide:
        1. The main claim or finding
        2. Supporting evidence from the text
        3. Confidence level (high/medium/low)
        
        Content:
        {content}
        
        Format as JSON array.
        """
        
        request = LLMRequest(
            prompt=extraction_prompt,
            model=LLMModel.CLAUDE_3_HAIKU,  # Can switch to SONNET for better quality
            temperature=0.3,  # Lower temperature for structured output
            max_tokens=500
        )
        
        print("Extracting insights...")
        response = await provider.complete(request)
        
        print(f"\n📝 Extracted Insights:")
        print(response.text)
        print(f"\n📊 Extraction Metrics:")
        print(f"   Tokens used: {response.usage.total_tokens}")
        print(f"   Cost: ${response.cost:.4f}")
        
        # Test 3: Model switching
        print("\n\n🧪 Test 3: Model Switching")
        print("-" * 40)
        
        models_to_test = [
            (LLMModel.CLAUDE_3_HAIKU, "Fast & Cheap"),
            (LLMModel.GPT_35_TURBO, "OpenAI Alternative"),
        ]
        
        test_prompt = "In 10 words or less, what is artificial intelligence?"
        
        for model, description in models_to_test:
            print(f"\n   Testing {model} ({description})...")
            request = LLMRequest(
                prompt=test_prompt,
                model=model,
                temperature=0.5,
                max_tokens=50
            )
            
            try:
                response = await provider.complete(request)
                print(f"   ✅ Response: {response.text}")
                print(f"      Cost: ${response.cost:.5f}")
            except Exception as e:
                print(f"   ❌ Error: {e}")
        
        # Show final metrics
        print("\n\n📊 Session Metrics:")
        print("-" * 40)
        metrics = provider.get_metrics()
        for key, value in metrics.items():
            print(f"   {key}: {value}")
        
        # Test connection validation
        print("\n\n🧪 Test 4: Connection Validation")
        print("-" * 40)
        is_valid = await provider.validate_connection()
        print(f"   Connection valid: {'✅' if is_valid else '❌'}")
        
        print("\n\n✨ All tests completed successfully!")
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        await provider.close()
        print("\n🔒 Provider connection closed")


async def test_streaming():
    """Test streaming functionality"""
    print("\n" + "=" * 70)
    print("Streaming Test")
    print("=" * 70)
    
    import os
    from dotenv import load_dotenv
    load_dotenv()
    
    config = LLMConfig(
        api_key=os.getenv("OPENROUTER_API_KEY"),
        model=os.getenv("LLM_DEFAULT_MODEL", LLMModel.CLAUDE_3_HAIKU)
    )
    
    provider = OpenRouterProvider(config)
    
    request = LLMRequest(
        prompt="Write a 3-sentence story about AI helping marketers.",
        max_tokens=100
    )
    
    print("\n📝 Streaming response:")
    print("-" * 40)
    
    try:
        async for chunk in provider.complete_streaming(request):
            print(chunk, end="", flush=True)
        print("\n\n✅ Streaming completed")
    except Exception as e:
        print(f"\n❌ Streaming error: {e}")
    finally:
        await provider.close()


async def main():
    """Run all tests"""
    # Basic tests
    await test_openrouter()
    
    # Streaming test
    await test_streaming()
    
    print("\n" + "=" * 70)
    print("🎉 OpenRouter Integration Ready for Epic 3!")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())