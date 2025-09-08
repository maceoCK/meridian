"""Unit tests for InsightQuery service."""

import pytest
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from uuid import uuid4
from datetime import datetime, timedelta
import json

from app.services.insight_query import InsightQueryService
from app.models.insight import Insight
from app.models.run import Run


@pytest.mark.unit
class TestInsightQueryService:
    """Test InsightQueryService."""
    
    @pytest.mark.asyncio
    async def test_search_insights_semantic(self, db_session, redis_client):
        """Test semantic search for insights."""
        # Arrange
        service = InsightQueryService(db=db_session, redis_client=redis_client)
        query = "machine learning trends"
        
        # Mock embeddings
        mock_embedding = [0.1] * 1536
        with patch('app.services.insight_query.get_embedding', return_value=mock_embedding):
            # Mock vector search results
            mock_results = [
                {
                    "id": str(uuid4()),
                    "content": "ML adoption is increasing",
                    "similarity": 0.95,
                    "type": "trend",
                    "confidence_score": 0.85
                }
            ]
            
            with patch.object(service, '_vector_search', return_value=mock_results):
                # Act
                results = await service.search_insights(
                    query=query,
                    use_semantic=True,
                    limit=10
                )
                
                # Assert
                assert len(results) > 0
                assert results[0]["similarity"] == 0.95
                assert "ML adoption" in results[0]["content"]
    
    @pytest.mark.asyncio
    async def test_search_insights_keyword(self, db_session, redis_client):
        """Test keyword search for insights."""
        # Arrange
        service = InsightQueryService(db=db_session, redis_client=redis_client)
        
        # Create test insights
        insights = [
            Insight(
                id=uuid4(),
                run_id=uuid4(),
                content="Machine learning is transforming industries",
                type="trend",
                confidence_score=0.9
            ),
            Insight(
                id=uuid4(),
                run_id=uuid4(),
                content="Data science requires strong statistics",
                type="finding",
                confidence_score=0.8
            )
        ]
        
        for insight in insights:
            db_session.add(insight)
        await db_session.commit()
        
        # Act
        results = await service.search_insights(
            query="machine learning",
            use_semantic=False,
            limit=10
        )
        
        # Assert - should find the ML insight
        assert any("machine learning" in r["content"].lower() for r in results)
    
    @pytest.mark.asyncio
    async def test_get_insights_by_run(self, db_session, redis_client):
        """Test getting insights by run ID."""
        # Arrange
        service = InsightQueryService(db=db_session, redis_client=redis_client)
        run_id = uuid4()
        
        # Create test insights for the run
        insights = [
            Insight(
                id=uuid4(),
                run_id=run_id,
                content=f"Insight {i}",
                type="finding",
                confidence_score=0.7 + i * 0.1
            )
            for i in range(3)
        ]
        
        for insight in insights:
            db_session.add(insight)
        await db_session.commit()
        
        # Act
        results = await service.get_insights_by_run(run_id)
        
        # Assert
        assert len(results) == 3
        assert all(r["run_id"] == str(run_id) for r in results)
    
    @pytest.mark.asyncio
    async def test_get_insights_by_source(self, db_session, redis_client):
        """Test getting insights by source ID."""
        # Arrange
        service = InsightQueryService(db=db_session, redis_client=redis_client)
        source_id = uuid4()
        
        # Create test insights with source
        insights = [
            Insight(
                id=uuid4(),
                run_id=uuid4(),
                content="Source-based insight",
                type="finding",
                confidence_score=0.8,
                extra_metadata={"source_ids": [str(source_id)]}
            )
        ]
        
        for insight in insights:
            db_session.add(insight)
        await db_session.commit()
        
        # Act
        results = await service.get_insights_by_source(source_id)
        
        # Assert
        assert len(results) > 0
        assert str(source_id) in results[0]["extra_metadata"]["source_ids"]
    
    @pytest.mark.asyncio
    async def test_aggregate_insights(self, db_session, redis_client):
        """Test aggregating insights by type."""
        # Arrange
        service = InsightQueryService(db=db_session, redis_client=redis_client)
        
        # Create various types of insights
        insight_types = ["trend", "trend", "finding", "anomaly", "trend"]
        for i, itype in enumerate(insight_types):
            insight = Insight(
                id=uuid4(),
                run_id=uuid4(),
                content=f"{itype} insight {i}",
                type=itype,
                confidence_score=0.7
            )
            db_session.add(insight)
        await db_session.commit()
        
        # Act
        aggregation = await service.aggregate_insights()
        
        # Assert
        assert aggregation["trend"] == 3
        assert aggregation["finding"] == 1
        assert aggregation["anomaly"] == 1
    
    @pytest.mark.asyncio
    async def test_filter_insights_by_confidence(self, db_session, redis_client):
        """Test filtering insights by confidence score."""
        # Arrange
        service = InsightQueryService(db=db_session, redis_client=redis_client)
        
        # Create insights with varying confidence
        confidence_scores = [0.5, 0.7, 0.9, 0.3, 0.85]
        for score in confidence_scores:
            insight = Insight(
                id=uuid4(),
                run_id=uuid4(),
                content=f"Insight with confidence {score}",
                type="finding",
                confidence_score=score
            )
            db_session.add(insight)
        await db_session.commit()
        
        # Act
        results = await service.filter_insights(min_confidence=0.7)
        
        # Assert
        assert len(results) == 3  # 0.7, 0.9, 0.85
        assert all(r["confidence_score"] >= 0.7 for r in results)
    
    @pytest.mark.asyncio
    async def test_get_similar_insights(self, db_session, redis_client):
        """Test finding similar insights."""
        # Arrange
        service = InsightQueryService(db=db_session, redis_client=redis_client)
        
        # Create source insight
        source_id = uuid4()
        source_insight = Insight(
            id=source_id,
            run_id=uuid4(),
            content="AI is transforming healthcare",
            type="trend",
            confidence_score=0.9
        )
        db_session.add(source_insight)
        await db_session.commit()
        
        # Mock vector similarity search
        with patch.object(service, '_find_similar_by_embedding') as mock_similar:
            mock_similar.return_value = [
                {
                    "id": str(uuid4()),
                    "content": "Medical AI advances rapidly",
                    "similarity": 0.92
                }
            ]
            
            # Act
            results = await service.get_similar_insights(
                insight_id=source_id,
                limit=5
            )
            
            # Assert
            assert len(results) > 0
            assert results[0]["similarity"] == 0.92
    
    @pytest.mark.asyncio
    async def test_export_insights_json(self, db_session, redis_client):
        """Test exporting insights to JSON format."""
        # Arrange
        service = InsightQueryService(db=db_session, redis_client=redis_client)
        run_id = uuid4()
        
        # Create test insights
        insights = [
            Insight(
                id=uuid4(),
                run_id=run_id,
                content="Export test insight",
                type="finding",
                confidence_score=0.8
            )
        ]
        
        for insight in insights:
            db_session.add(insight)
        await db_session.commit()
        
        # Act
        json_export = await service.export_insights(
            run_id=run_id,
            format="json"
        )
        
        # Assert
        data = json.loads(json_export)
        assert len(data) == 1
        assert data[0]["content"] == "Export test insight"
    
    @pytest.mark.asyncio
    async def test_cache_search_results(self, db_session, redis_client):
        """Test caching of search results."""
        # Arrange
        service = InsightQueryService(db=db_session, redis_client=redis_client)
        query = "test query for caching"
        
        # Mock search results
        mock_results = [{"id": str(uuid4()), "content": "Cached result"}]
        
        # Act - First search (cache miss)
        with patch.object(service, '_perform_search', return_value=mock_results):
            results1 = await service.search_insights(query=query)
        
        # Act - Second search (cache hit)
        results2 = await service.search_insights(query=query)
        
        # Assert
        assert results1 == results2
        
        # Verify cache was used
        cache_key = f"search:{query}:semantic:True"
        cached = await redis_client.get(cache_key)
        assert cached is not None
    
    @pytest.mark.asyncio
    async def test_update_insight_validation(self, db_session, redis_client):
        """Test updating insight validation status."""
        # Arrange
        service = InsightQueryService(db=db_session, redis_client=redis_client)
        
        # Create insight
        insight_id = uuid4()
        insight = Insight(
            id=insight_id,
            run_id=uuid4(),
            content="Insight to validate",
            type="finding",
            confidence_score=0.7,
            is_validated=False
        )
        db_session.add(insight)
        await db_session.commit()
        
        # Act
        updated = await service.validate_insight(
            insight_id=insight_id,
            validation_notes="Verified by expert"
        )
        
        # Assert
        assert updated["is_validated"] is True
        assert updated["validation_notes"] == "Verified by expert"
        assert updated["validated_at"] is not None