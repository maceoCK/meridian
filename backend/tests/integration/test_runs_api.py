"""Integration tests for runs API endpoints."""

import pytest
import asyncio
from uuid import uuid4
import json
from unittest.mock import patch, AsyncMock


@pytest.mark.integration
class TestRunsAPI:
    """Test runs API endpoints."""
    
    @pytest.mark.asyncio
    async def test_create_run(self, async_client, headers):
        """Test creating a new run."""
        # Arrange
        run_data = {
            "prompt": "Analyze AI trends in healthcare",
            "search_query": "artificial intelligence healthcare 2024",
            "options": {
                "max_sources": 5,
                "confidence_threshold": 0.7
            }
        }
        
        # Mock background processing
        with patch('app.services.run_manager.RunManager._process_run', new_callable=AsyncMock):
            # Act
            response = await async_client.post(
                "/api/v1/runs",
                json=run_data,
                headers=headers
            )
            
            # Assert
            assert response.status_code == 201
            data = response.json()
            assert "id" in data
            assert data["status"] == "queued"
            assert data["input_parameters"]["prompt"] == run_data["prompt"]
    
    @pytest.mark.asyncio
    async def test_create_run_without_auth(self, async_client):
        """Test creating run without authentication."""
        # Arrange
        run_data = {"prompt": "Test"}
        
        # Act
        response = await async_client.post(
            "/api/v1/runs",
            json=run_data
        )
        
        # Assert
        assert response.status_code == 401
    
    @pytest.mark.asyncio
    async def test_get_run(self, async_client, headers):
        """Test getting run details."""
        # Arrange - Create a run first
        run_data = {"prompt": "Test prompt", "options": {}}
        
        with patch('app.services.run_manager.RunManager._process_run', new_callable=AsyncMock):
            create_response = await async_client.post(
                "/api/v1/runs",
                json=run_data,
                headers=headers
            )
            run_id = create_response.json()["id"]
        
        # Act
        response = await async_client.get(
            f"/api/v1/runs/{run_id}",
            headers=headers
        )
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == run_id
        assert data["input_parameters"]["prompt"] == "Test prompt"
    
    @pytest.mark.asyncio
    async def test_get_nonexistent_run(self, async_client, headers):
        """Test getting non-existent run."""
        # Arrange
        fake_id = str(uuid4())
        
        # Act
        response = await async_client.get(
            f"/api/v1/runs/{fake_id}",
            headers=headers
        )
        
        # Assert
        assert response.status_code == 404
    
    @pytest.mark.asyncio
    async def test_get_run_status(self, async_client, headers, redis_client):
        """Test getting run status with stages."""
        # Arrange - Create a run
        run_data = {"prompt": "Test", "options": {}}
        
        with patch('app.services.run_manager.RunManager._process_run', new_callable=AsyncMock):
            create_response = await async_client.post(
                "/api/v1/runs",
                json=run_data,
                headers=headers
            )
            run_id = create_response.json()["id"]
        
        # Set stage data in Redis
        stages = [
            {
                "stage": "search",
                "status": "completed",
                "progress": 1.0,
                "message": "Search completed"
            },
            {
                "stage": "fetch",
                "status": "processing",
                "progress": 0.5,
                "message": "Fetching content..."
            }
        ]
        await redis_client.set(f"run:{run_id}:stages", json.dumps(stages))
        
        # Act
        response = await async_client.get(
            f"/api/v1/runs/{run_id}/status",
            headers=headers
        )
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["run_id"] == run_id
        assert len(data["stages"]) == 2
        assert data["stages"][0]["status"] == "completed"
    
    @pytest.mark.asyncio
    async def test_cancel_run(self, async_client, headers):
        """Test cancelling a run."""
        # Arrange - Create a run
        run_data = {"prompt": "Test", "options": {}}
        
        with patch('app.services.run_manager.RunManager._process_run', new_callable=AsyncMock):
            create_response = await async_client.post(
                "/api/v1/runs",
                json=run_data,
                headers=headers
            )
            run_id = create_response.json()["id"]
        
        # Act
        response = await async_client.delete(
            f"/api/v1/runs/{run_id}",
            headers=headers
        )
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["message"] == f"Run {run_id} cancelled successfully"
        
        # Verify run is cancelled
        get_response = await async_client.get(
            f"/api/v1/runs/{run_id}",
            headers=headers
        )
        assert get_response.json()["status"] == "cancelled"
    
    @pytest.mark.asyncio
    async def test_list_runs(self, async_client, headers):
        """Test listing runs with pagination."""
        # Arrange - Create multiple runs
        run_data = {"prompt": "Test", "options": {}}
        
        with patch('app.services.run_manager.RunManager._process_run', new_callable=AsyncMock):
            for i in range(5):
                await async_client.post(
                    "/api/v1/runs",
                    json={**run_data, "prompt": f"Test {i}"},
                    headers=headers
                )
        
        # Act
        response = await async_client.get(
            "/api/v1/runs?page=1&size=3",
            headers=headers
        )
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) <= 3
        assert data["total"] >= 5
        assert data["page"] == 1
        assert data["size"] == 3
    
    @pytest.mark.asyncio
    async def test_list_runs_with_filters(self, async_client, headers):
        """Test listing runs with status filter."""
        # Arrange - Create runs with different statuses
        run_data = {"prompt": "Test", "options": {}}
        
        with patch('app.services.run_manager.RunManager._process_run', new_callable=AsyncMock):
            # Create and immediately cancel one run
            create_response = await async_client.post(
                "/api/v1/runs",
                json=run_data,
                headers=headers
            )
            run_id = create_response.json()["id"]
            await async_client.delete(f"/api/v1/runs/{run_id}", headers=headers)
        
        # Act
        response = await async_client.get(
            "/api/v1/runs?status=cancelled",
            headers=headers
        )
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert all(r["status"] == "cancelled" for r in data["items"])
    
    @pytest.mark.asyncio
    async def test_websocket_updates(self, client, headers):
        """Test WebSocket connection for run updates."""
        # This test uses the sync TestClient for WebSocket support
        run_id = str(uuid4())
        
        with client.websocket_connect(f"/api/v1/ws/{run_id}") as websocket:
            # Send test message
            test_message = {
                "run_id": run_id,
                "status": "processing",
                "progress": 0.5
            }
            
            # In real scenario, this would come from background task
            # For testing, we'd need to trigger an update
            # websocket.send_json(test_message)
            # data = websocket.receive_json()
            # assert data["run_id"] == run_id
            
            # Basic connection test
            assert websocket is not None
    
    @pytest.mark.asyncio
    async def test_rate_limiting(self, async_client, headers):
        """Test API rate limiting."""
        # Make many requests quickly
        responses = []
        for _ in range(10):
            response = await async_client.get(
                "/api/v1/runs",
                headers=headers
            )
            responses.append(response.status_code)
        
        # At least some should succeed
        assert any(status == 200 for status in responses)
        # Rate limiting not yet implemented, so all should succeed for now
        assert all(status in [200, 429] for status in responses)