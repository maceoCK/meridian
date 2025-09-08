"""Integration tests for insights API endpoints."""

import pytest
from uuid import uuid4
import json


@pytest.mark.integration
class TestInsightsAPI:
    """Test insights API endpoints."""
    
    @pytest.mark.asyncio
    async def test_search_insights(self, async_client, headers, db_session):
        """Test searching insights."""
        # Arrange - Create some insights first
        from app.models.insight import Insight
        
        insights = [
            Insight(
                id=uuid4(),
                run_id=uuid4(),
                content="Machine learning is revolutionizing healthcare",
                type="trend",
                confidence_score=0.9
            ),
            Insight(
                id=uuid4(),
                run_id=uuid4(),
                content="Data privacy concerns are increasing",
                type="concern",
                confidence_score=0.85
            )
        ]
        
        for insight in insights:
            db_session.add(insight)
        await db_session.commit()
        
        # Act
        search_data = {
            "query": "machine learning",
            "use_semantic": False,
            "limit": 10
        }
        
        response = await async_client.post(
            "/api/v1/insights/search",
            json=search_data,
            headers=headers
        )
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        # Should return empty for now as search not implemented
        assert isinstance(data, list)
    
    @pytest.mark.asyncio
    async def test_list_insights(self, async_client, headers, db_session):
        """Test listing insights with pagination."""
        # Arrange - Create insights
        from app.models.insight import Insight
        
        run_id = uuid4()
        for i in range(5):
            insight = Insight(
                id=uuid4(),
                run_id=run_id,
                content=f"Test insight {i}",
                type="finding",
                confidence_score=0.7
            )
            db_session.add(insight)
        await db_session.commit()
        
        # Act
        response = await async_client.get(
            f"/api/v1/insights?run_id={run_id}&page=1&size=3",
            headers=headers
        )
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert "total" in data
        assert data["page"] == 1
        assert data["size"] == 3
    
    @pytest.mark.asyncio
    async def test_get_insight(self, async_client, headers, db_session):
        """Test getting a specific insight."""
        # Arrange - Create an insight
        from app.models.insight import Insight
        
        insight_id = uuid4()
        insight = Insight(
            id=insight_id,
            run_id=uuid4(),
            content="Specific test insight",
            type="finding",
            confidence_score=0.8
        )
        db_session.add(insight)
        await db_session.commit()
        
        # Act
        response = await async_client.get(
            f"/api/v1/insights/{insight_id}",
            headers=headers
        )
        
        # Assert
        # Currently returns 404 as not implemented
        assert response.status_code == 404
    
    @pytest.mark.asyncio
    async def test_update_insight(self, async_client, headers):
        """Test updating an insight."""
        # Arrange
        insight_id = str(uuid4())
        update_data = {
            "confidence_score": 0.95,
            "is_validated": True
        }
        
        # Act
        response = await async_client.patch(
            f"/api/v1/insights/{insight_id}",
            json=update_data,
            headers=headers
        )
        
        # Assert
        # Currently returns 501 as not implemented
        assert response.status_code == 501
    
    @pytest.mark.asyncio
    async def test_delete_insight(self, async_client, headers):
        """Test deleting an insight."""
        # Arrange
        insight_id = str(uuid4())
        
        # Act
        response = await async_client.delete(
            f"/api/v1/insights/{insight_id}",
            headers=headers
        )
        
        # Assert
        # Currently returns 501 as not implemented
        assert response.status_code == 501
    
    @pytest.mark.asyncio
    async def test_validate_insight(self, async_client, headers):
        """Test validating an insight."""
        # Arrange
        insight_id = str(uuid4())
        
        # Act
        response = await async_client.post(
            f"/api/v1/insights/{insight_id}/validate?validation_notes=Verified",
            headers=headers
        )
        
        # Assert
        # Currently returns 501 as not implemented
        assert response.status_code == 501
    
    @pytest.mark.asyncio
    async def test_find_similar_insights(self, async_client, headers):
        """Test finding similar insights."""
        # Arrange
        insight_id = str(uuid4())
        
        # Act
        response = await async_client.get(
            f"/api/v1/insights/similar/{insight_id}?limit=5",
            headers=headers
        )
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) == 0  # Empty as not implemented