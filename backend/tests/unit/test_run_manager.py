"""Unit tests for RunManager service."""

import pytest
from unittest.mock import Mock, AsyncMock, patch
from uuid import uuid4
from datetime import datetime

from app.services.run_manager import RunManager
from app.api.v1.schemas.runs import RunStatus, RunStage, RunOptions
from app.models.run import Run


@pytest.mark.unit
class TestRunManager:
    """Test RunManager service."""
    
    @pytest.mark.asyncio
    async def test_create_run(self, db_session, redis_client):
        """Test creating a new run."""
        # Arrange
        manager = RunManager(db=db_session, redis_client=redis_client)
        prompt = "Test prompt for analysis"
        search_query = "test search"
        options = RunOptions()
        
        # Act
        with patch.object(manager, '_process_run', new_callable=AsyncMock):
            run = await manager.create_run(
                prompt=prompt,
                search_query=search_query,
                options=options
            )
        
        # Assert
        assert run is not None
        assert run.id is not None
        assert run.status == RunStatus.QUEUED.value
        assert run.input_parameters["prompt"] == prompt
        assert run.input_parameters["search_query"] == search_query
    
    @pytest.mark.asyncio
    async def test_get_run(self, db_session, redis_client):
        """Test getting a run by ID."""
        # Arrange
        manager = RunManager(db=db_session, redis_client=redis_client)
        
        # Create a run first
        with patch.object(manager, '_process_run', new_callable=AsyncMock):
            created_run = await manager.create_run(
                prompt="Test prompt",
                options=RunOptions()
            )
        
        # Act
        retrieved_run = await manager.get_run(created_run.id)
        
        # Assert
        assert retrieved_run is not None
        assert retrieved_run.id == created_run.id
        assert retrieved_run.status == created_run.status
    
    @pytest.mark.asyncio
    async def test_get_run_not_found(self, db_session, redis_client):
        """Test getting a non-existent run."""
        # Arrange
        manager = RunManager(db=db_session, redis_client=redis_client)
        fake_id = str(uuid4())
        
        # Act
        run = await manager.get_run(fake_id)
        
        # Assert
        assert run is None
    
    @pytest.mark.asyncio
    async def test_cancel_run(self, db_session, redis_client):
        """Test cancelling a run."""
        # Arrange
        manager = RunManager(db=db_session, redis_client=redis_client)
        
        # Create a run
        with patch.object(manager, '_process_run', new_callable=AsyncMock):
            run = await manager.create_run(
                prompt="Test prompt",
                options=RunOptions()
            )
        
        # Act
        cancelled = await manager.cancel_run(run.id)
        
        # Assert
        assert cancelled is True
        updated_run = await manager.get_run(run.id)
        assert updated_run.status == RunStatus.CANCELLED.value
    
    @pytest.mark.asyncio
    async def test_cancel_completed_run(self, db_session, redis_client):
        """Test cancelling an already completed run."""
        # Arrange
        manager = RunManager(db=db_session, redis_client=redis_client)
        
        # Create and complete a run
        with patch.object(manager, '_process_run', new_callable=AsyncMock):
            run = await manager.create_run(
                prompt="Test prompt",
                options=RunOptions()
            )
        
        # Manually set to completed
        run.status = RunStatus.COMPLETED.value
        await db_session.commit()
        
        # Act
        cancelled = await manager.cancel_run(run.id)
        
        # Assert
        assert cancelled is False
    
    @pytest.mark.asyncio
    async def test_get_run_status(self, db_session, redis_client):
        """Test getting run status."""
        # Arrange
        manager = RunManager(db=db_session, redis_client=redis_client)
        
        # Create a run
        with patch.object(manager, '_process_run', new_callable=AsyncMock):
            run = await manager.create_run(
                prompt="Test prompt",
                options=RunOptions()
            )
        
        # Set some stage data in Redis
        stages = [
            {
                "stage": RunStage.SEARCH.value,
                "status": RunStatus.COMPLETED.value,
                "progress": 1.0,
                "message": "Search completed"
            },
            {
                "stage": RunStage.FETCH.value,
                "status": RunStatus.PROCESSING.value,
                "progress": 0.5,
                "message": "Fetching content..."
            }
        ]
        
        import json
        await redis_client.set(f"run:{run.id}:stages", json.dumps(stages))
        
        # Act
        status = await manager.get_run_status(run.id)
        
        # Assert
        assert status is not None
        assert status["run_id"] == run.id
        assert status["status"] == RunStatus.QUEUED.value
        assert len(status["stages"]) == 2
        assert status["stages"][0]["stage"] == RunStage.SEARCH.value
    
    @pytest.mark.asyncio
    async def test_update_stage(self, db_session, redis_client):
        """Test updating stage status."""
        # Arrange
        manager = RunManager(db=db_session, redis_client=redis_client)
        run_id = str(uuid4())
        
        # Act
        await manager._update_stage(
            run_id=run_id,
            stage=RunStage.SEARCH,
            status=RunStatus.PROCESSING,
            progress=0.5,
            message="Searching..."
        )
        
        # Assert
        import json
        stages_data = await redis_client.get(f"run:{run_id}:stages")
        stages = json.loads(stages_data)
        
        assert len(stages) == 1
        assert stages[0]["stage"] == RunStage.SEARCH.value
        assert stages[0]["status"] == RunStatus.PROCESSING.value
        assert stages[0]["progress"] == 0.5
        assert stages[0]["message"] == "Searching..."
    
    @pytest.mark.asyncio
    async def test_publish_status(self, db_session, redis_client):
        """Test publishing status updates."""
        # Arrange
        manager = RunManager(db=db_session, redis_client=redis_client)
        run_id = str(uuid4())
        
        # Subscribe to updates
        pubsub = redis_client.pubsub()
        await pubsub.subscribe(f"run:{run_id}:status")
        
        # Act
        await manager._publish_status(
            run_id=run_id,
            status=RunStatus.PROCESSING,
            progress=0.75,
            message="Processing..."
        )
        
        # Get message (skip subscription confirmation)
        await pubsub.get_message(timeout=1)
        message = await pubsub.get_message(timeout=1)
        
        # Assert
        assert message is not None
        import json
        data = json.loads(message["data"])
        assert data["run_id"] == run_id
        assert data["status"] == RunStatus.PROCESSING.value
        assert data["progress"] == 0.75
        assert data["message"] == "Processing..."
        
        # Cleanup
        await pubsub.unsubscribe()
        await pubsub.close()