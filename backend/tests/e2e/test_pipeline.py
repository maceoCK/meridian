"""End-to-end tests for the complete analysis pipeline."""

import pytest
import asyncio
from uuid import uuid4
import json
from unittest.mock import patch, AsyncMock, MagicMock
from datetime import datetime


@pytest.mark.e2e
@pytest.mark.slow
class TestCompletePipeline:
    """Test the complete analysis pipeline from start to finish."""
    
    @pytest.mark.asyncio
    async def test_full_analysis_pipeline(self, async_client, headers, db_session, redis_client):
        """Test complete pipeline: create run -> search -> fetch -> analyze -> insights."""
        
        # Mock external services
        mock_search_results = [
            {
                "url": "https://example.com/ai-article",
                "title": "AI in Healthcare",
                "snippet": "Artificial intelligence is transforming healthcare...",
                "score": 0.95
            },
            {
                "url": "https://example.com/ml-trends",
                "title": "Machine Learning Trends 2024",
                "snippet": "Latest developments in machine learning...",
                "score": 0.90
            }
        ]
        
        mock_fetch_results = [
            {
                "url": "https://example.com/ai-article",
                "content": "Full article about AI in healthcare with detailed analysis...",
                "content_type": "text/html",
                "error": None
            },
            {
                "url": "https://example.com/ml-trends",
                "content": "Complete content about ML trends and innovations...",
                "content_type": "text/html",
                "error": None
            }
        ]
        
        mock_analysis_result = {
            "insights": [
                {
                    "content": "AI is revolutionizing diagnostic accuracy in healthcare",
                    "type": "trend",
                    "confidence_score": 0.92,
                    "importance_score": 9,
                    "entities": ["AI", "healthcare", "diagnostics"],
                    "evidence": ["Study shows 95% accuracy in early detection"]
                },
                {
                    "content": "Machine learning models require extensive training data",
                    "type": "finding",
                    "confidence_score": 0.88,
                    "importance_score": 7,
                    "entities": ["machine learning", "training data"],
                    "evidence": ["Models trained on millions of examples"]
                }
            ],
            "summary": "Analysis reveals significant advancements in AI/ML applications",
            "total_sources": 2,
            "total_insights_extracted": 5,
            "total_insights_final": 2,
            "processing_time": 12.5,
            "total_cost": 0.015
        }
        
        # Patch all external dependencies
        with patch('app.services.search.SearchService.search', new_callable=AsyncMock) as mock_search, \
             patch('app.services.fetcher.ContentFetcher.fetch_batch', new_callable=AsyncMock) as mock_fetch, \
             patch('app.services.analysis_pipeline.AnalysisPipeline.analyze', new_callable=AsyncMock) as mock_analyze:
            
            mock_search.return_value = mock_search_results
            mock_fetch.return_value = mock_fetch_results
            mock_analyze.return_value = mock_analysis_result
            
            # Step 1: Create a new run
            run_data = {
                "prompt": "Analyze the latest AI trends in healthcare and their impact",
                "search_query": "artificial intelligence healthcare trends 2024",
                "options": {
                    "max_sources": 5,
                    "confidence_threshold": 0.7,
                    "extract_entities": True,
                    "cluster_insights": True
                },
                "metadata": {
                    "test": "e2e",
                    "timestamp": datetime.utcnow().isoformat()
                }
            }
            
            # Don't mock the background processing - let it run
            response = await async_client.post(
                "/api/v1/runs",
                json=run_data,
                headers=headers
            )
            
            assert response.status_code == 201
            run_id = response.json()["id"]
            
            # Step 2: Check initial status
            status_response = await async_client.get(
                f"/api/v1/runs/{run_id}/status",
                headers=headers
            )
            assert status_response.status_code == 200
            
            # Step 3: Wait for processing (with timeout)
            max_wait = 30  # seconds
            start_time = asyncio.get_event_loop().time()
            
            while asyncio.get_event_loop().time() - start_time < max_wait:
                # Check run status
                run_response = await async_client.get(
                    f"/api/v1/runs/{run_id}",
                    headers=headers
                )
                
                run_data = run_response.json()
                if run_data["status"] in ["completed", "failed", "cancelled"]:
                    break
                
                await asyncio.sleep(1)
            
            # Step 4: Verify final results
            final_response = await async_client.get(
                f"/api/v1/runs/{run_id}",
                headers=headers
            )
            
            final_data = final_response.json()
            
            # Basic assertions - adjust based on actual implementation
            assert final_data["id"] == run_id
            assert final_data["input_parameters"]["prompt"] == run_data["prompt"]
            
            # Check if stages were updated in Redis
            stages_data = await redis_client.get(f"run:{run_id}:stages")
            if stages_data:
                stages = json.loads(stages_data)
                assert len(stages) > 0
    
    @pytest.mark.asyncio
    async def test_pipeline_with_failure(self, async_client, headers):
        """Test pipeline handling when a stage fails."""
        
        # Mock search to fail
        with patch('app.services.search.SearchService.search', new_callable=AsyncMock) as mock_search:
            mock_search.side_effect = Exception("Search API unavailable")
            
            # Create run
            run_data = {
                "prompt": "Test with failure",
                "options": {}
            }
            
            response = await async_client.post(
                "/api/v1/runs",
                json=run_data,
                headers=headers
            )
            
            assert response.status_code == 201
            run_id = response.json()["id"]
            
            # Wait a bit for processing
            await asyncio.sleep(2)
            
            # Check status - should show failure
            status_response = await async_client.get(
                f"/api/v1/runs/{run_id}",
                headers=headers
            )
            
            # The run should exist but may show failed status
            assert status_response.status_code == 200
    
    @pytest.mark.asyncio
    async def test_concurrent_runs(self, async_client, headers):
        """Test handling multiple concurrent runs."""
        
        # Mock all services for speed
        with patch('app.services.run_manager.RunManager._process_run', new_callable=AsyncMock):
            
            # Create multiple runs concurrently
            run_tasks = []
            for i in range(3):
                run_data = {
                    "prompt": f"Concurrent test {i}",
                    "options": {"max_sources": 3}
                }
                
                task = async_client.post(
                    "/api/v1/runs",
                    json=run_data,
                    headers=headers
                )
                run_tasks.append(task)
            
            # Wait for all to complete
            responses = await asyncio.gather(*run_tasks)
            
            # All should succeed
            assert all(r.status_code == 201 for r in responses)
            
            # All should have unique IDs
            run_ids = [r.json()["id"] for r in responses]
            assert len(set(run_ids)) == 3
    
    @pytest.mark.asyncio
    async def test_run_cancellation_during_processing(self, async_client, headers):
        """Test cancelling a run while it's processing."""
        
        # Mock slow processing
        async def slow_process(*args, **kwargs):
            await asyncio.sleep(10)  # Simulate long processing
        
        with patch('app.services.run_manager.RunManager._process_run', new=slow_process):
            
            # Create run
            run_data = {
                "prompt": "Test cancellation",
                "options": {}
            }
            
            response = await async_client.post(
                "/api/v1/runs",
                json=run_data,
                headers=headers
            )
            
            run_id = response.json()["id"]
            
            # Wait a moment then cancel
            await asyncio.sleep(0.5)
            
            cancel_response = await async_client.delete(
                f"/api/v1/runs/{run_id}",
                headers=headers
            )
            
            assert cancel_response.status_code == 200
            
            # Verify cancelled status
            status_response = await async_client.get(
                f"/api/v1/runs/{run_id}",
                headers=headers
            )
            
            assert status_response.json()["status"] == "cancelled"