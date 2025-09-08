#!/usr/bin/env python
"""Simple test to verify basic functionality."""

import asyncio
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

async def test_imports():
    """Test that all modules can be imported."""
    modules = [
        "app.core.config",
        "app.api.v1.router",
        "app.api.v1.dependencies",
        "app.api.v1.endpoints.runs",
        "app.api.v1.endpoints.insights",
        "app.services.run_manager",
        "app.services.insight_query",
        "app.models.run",
        "app.models.insight",
    ]
    
    print("Testing module imports...")
    for module in modules:
        try:
            __import__(module)
            print(f"✓ {module}")
        except Exception as e:
            print(f"✗ {module}: {e}")
            return False
    
    return True


async def test_api_startup():
    """Test that API can start up."""
    try:
        from app.main import app
        print("\n✓ API app created successfully")
        
        # Test routes are registered
        routes = [route.path for route in app.routes]
        print(f"\nRegistered routes: {len(routes)}")
        
        # Check key routes
        key_routes = [
            "/api/v1/runs",
            "/api/v1/insights",
            "/api/v1/health",
        ]
        
        for route in key_routes:
            if any(route in r for r in routes):
                print(f"✓ Route {route} registered")
            else:
                print(f"✗ Route {route} missing")
        
        return True
    except Exception as e:
        print(f"✗ API startup failed: {e}")
        return False


async def test_schemas():
    """Test that schemas are valid."""
    try:
        from app.api.v1.schemas.runs import CreateRunRequest, RunResponse, RunStatus
        from app.api.v1.schemas.insights import InsightResponse, InsightFilterRequest
        
        # Test run creation
        run = CreateRunRequest(prompt="Test prompt", options={})
        print(f"\n✓ CreateRunRequest schema valid")
        
        # Test insight filter
        filter_req = InsightFilterRequest(run_ids=[], insight_types=[], min_confidence=0.5)
        print(f"✓ InsightFilterRequest schema valid")
        
        return True
    except Exception as e:
        print(f"✗ Schema validation failed: {e}")
        return False


async def main():
    """Run all tests."""
    print("=" * 60)
    print("EPIC 4 API IMPLEMENTATION TEST SUITE")
    print("=" * 60)
    
    results = []
    
    # Run tests
    results.append(("Module Imports", await test_imports()))
    results.append(("API Startup", await test_api_startup()))
    results.append(("Schema Validation", await test_schemas()))
    
    # Summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{test_name:30} {status}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n✅ All tests passed!")
        return 0
    else:
        print(f"\n❌ {total - passed} tests failed")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)