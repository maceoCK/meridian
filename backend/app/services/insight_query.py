"""Service for querying and filtering insights."""

import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, desc, asc
from sqlalchemy.orm import selectinload

from app.models.insight import Insight, InsightEntity, InsightEvidence
from app.api.v1.schemas.insights import InsightFilterRequest

logger = logging.getLogger(__name__)


class InsightQueryService:
    """Service for querying insights with advanced filtering."""
    
    def __init__(self, db: AsyncSession):
        """
        Initialize insight query service.
        
        Args:
            db: Database session
        """
        self.db = db
    
    async def get_insight(self, insight_id: str) -> Optional[Insight]:
        """
        Get insight by ID with all relationships.
        
        Args:
            insight_id: Insight ID
            
        Returns:
            Insight object or None
        """
        result = await self.db.execute(
            select(Insight)
            .options(
                # selectinload(Insight.entities),  # Entities relationship not defined in model
                selectinload(Insight.evidence)
            )
            .where(Insight.id == insight_id)
        )
        return result.scalar_one_or_none()
    
    async def query_insights(
        self,
        filters: InsightFilterRequest,
        page: int = 1,
        limit: int = 20,
        sort_by: str = "created_at",
        sort_order: str = "desc"
    ) -> tuple[List[Insight], int]:
        """
        Query insights with filters and pagination.
        
        Args:
            filters: Filter request
            page: Page number
            limit: Items per page
            sort_by: Sort field
            sort_order: Sort order (asc/desc)
            
        Returns:
            Tuple of (insights, total_count)
        """
        # Build base query
        query = select(Insight).options(
            # selectinload(Insight.entities),  # Entities relationship not defined in model
            selectinload(Insight.evidence)
        )
        
        # Apply filters
        conditions = []
        
        if filters.run_id:
            conditions.append(Insight.run_id == filters.run_id)
        
        if filters.types:
            conditions.append(Insight.insight_type.in_([t.value for t in filters.types]))
        
        if filters.min_confidence is not None:
            conditions.append(Insight.confidence_score >= filters.min_confidence)
        
        if filters.max_confidence is not None:
            conditions.append(Insight.confidence_score <= filters.max_confidence)
        
        if filters.min_importance is not None:
            conditions.append(Insight.importance_score >= filters.min_importance)
        
        if filters.max_importance is not None:
            conditions.append(Insight.importance_score <= filters.max_importance)
        
        if filters.from_date:
            conditions.append(Insight.created_at >= filters.from_date)
        
        if filters.to_date:
            conditions.append(Insight.created_at <= filters.to_date)
        
        if filters.search:
            conditions.append(Insight.content.ilike(f"%{filters.search}%"))
        
        # Apply entity filter
        if filters.entities:
            # Entity filtering disabled - Entity model not available
            # Would need to implement entity filtering with proper model
            pass
        
        # Apply tag filter (tags are stored as JSON array in Insight.tags)
        if filters.tags:
            tag_conditions = []
            for tag in filters.tags:
                tag_conditions.append(Insight.tags.contains([tag]))
            conditions.append(or_(*tag_conditions))
        
        # Apply all conditions
        if conditions:
            query = query.where(and_(*conditions))
        
        # Get total count
        count_query = select(func.count()).select_from(query.subquery())
        total = await self.db.scalar(count_query)
        
        # Apply sorting
        sort_column = getattr(Insight, sort_by, None) if sort_by else Insight.created_at
        if sort_order == "desc":
            query = query.order_by(desc(sort_column))
        else:
            query = query.order_by(asc(sort_column))
        
        # Apply pagination
        offset = (page - 1) * limit
        query = query.offset(offset).limit(limit)
        
        # Execute query
        result = await self.db.execute(query)
        insights = result.scalars().all()
        
        return insights, total
    
    async def get_insights_summary(
        self,
        run_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get summary statistics for insights.
        
        Args:
            run_id: Optional run ID to filter by
            
        Returns:
            Summary statistics
        """
        # Base query
        base_conditions = []
        if run_id:
            base_conditions.append(Insight.run_id == run_id)
        
        # Total count
        total_query = select(func.count()).select_from(Insight)
        if base_conditions:
            total_query = total_query.where(and_(*base_conditions))
        total = await self.db.scalar(total_query) or 0
        
        # By type
        type_query = (
            select(
                Insight.insight_type,
                func.count().label("count")
            )
            .group_by(Insight.insight_type)
        )
        if base_conditions:
            type_query = type_query.where(and_(*base_conditions))
        
        type_result = await self.db.execute(type_query)
        by_type = {row.insight_type: row.count for row in type_result}
        
        # By confidence level
        confidence_ranges = [
            ("low", 0.0, 0.5),
            ("medium", 0.5, 0.8),
            ("high", 0.8, 1.0)
        ]
        
        by_confidence = {}
        for level, min_conf, max_conf in confidence_ranges:
            conf_query = select(func.count()).select_from(Insight).where(
                and_(
                    Insight.confidence_score >= min_conf,
                    Insight.confidence_score < max_conf,
                    *base_conditions
                )
            )
            count = await self.db.scalar(conf_query) or 0
            by_confidence[level] = count
        
        # Average scores
        avg_query = select(
            func.avg(Insight.confidence_score).label("avg_confidence"),
            func.avg(Insight.importance_score).label("avg_importance")
        )
        if base_conditions:
            avg_query = avg_query.where(and_(*base_conditions))
        
        avg_result = await self.db.execute(avg_query)
        avg_row = avg_result.one()
        
        # Top entities - disabled as Entity model not available
        top_entities = []
        
        return {
            "total_insights": total,
            "by_type": by_type,
            "by_confidence": by_confidence,
            "avg_confidence": float(avg_row.avg_confidence or 0),
            "avg_importance": float(avg_row.avg_importance or 0),
            "top_entities": top_entities
        }
    
    async def group_insights(
        self,
        group_by: str,
        run_id: Optional[str] = None,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Group insights by a specified field.
        
        Args:
            group_by: Field to group by (type, confidence_level, source)
            run_id: Optional run ID to filter by
            limit: Maximum number of groups
            
        Returns:
            List of grouped results
        """
        base_conditions = []
        if run_id:
            base_conditions.append(Insight.run_id == run_id)
        
        if group_by == "type":
            query = (
                select(
                    Insight.type.label("group"),
                    func.count().label("count"),
                    func.avg(Insight.confidence_score).label("avg_confidence"),
                    func.avg(Insight.importance_score).label("avg_importance")
                )
                .group_by(Insight.type)
                .order_by(desc("count"))
                .limit(limit)
            )
        
        elif group_by == "confidence_level":
            # Group by confidence ranges
            groups = []
            for level, min_conf, max_conf in [
                ("low", 0.0, 0.5),
                ("medium", 0.5, 0.8),
                ("high", 0.8, 1.0)
            ]:
                query = select(
                    func.count(),
                    func.avg(Insight.importance_score)
                ).select_from(Insight).where(
                    and_(
                        Insight.confidence_score >= min_conf,
                        Insight.confidence_score < max_conf,
                        *base_conditions
                    )
                )
                result = await self.db.execute(query)
                row = result.one()
                groups.append({
                    "group": level,
                    "count": row[0] or 0,
                    "avg_importance": float(row[1] or 0)
                })
            return groups
        
        elif group_by == "source":
            # Group by source (simplified - would need join with sources table)
            query = (
                select(
                    func.jsonb_array_elements_text(Insight.extra_metadata["source_ids"]).label("group"),
                    func.count().label("count")
                )
                .group_by("group")
                .order_by(desc("count"))
                .limit(limit)
            )
        
        else:
            raise ValueError(f"Invalid group_by field: {group_by}")
        
        if base_conditions:
            query = query.where(and_(*base_conditions))
        
        result = await self.db.execute(query)

        return [
            {
                "group": getattr(row, "group", None) or getattr(row, "insight_type", None),
                "count": getattr(row, "count", None) or getattr(row, "count_1", None),
                "avg_confidence": float(getattr(row, "avg_confidence", 0)) if hasattr(row, "avg_confidence") else None,
                "avg_importance": float(getattr(row, "avg_importance", 0)) if hasattr(row, "avg_importance") else None
            }
            for row in result
        ]
    
    async def search_insights(
        self,
        search_term: str,
        run_id: Optional[str] = None,
        limit: int = 20
    ) -> List[Insight]:
        """
        Full-text search for insights.
        
        Args:
            search_term: Search term
            run_id: Optional run ID to filter by
            limit: Maximum results
            
        Returns:
            List of matching insights
        """
        query = (
            select(Insight)
            .options(
                # selectinload(Insight.entities),  # Entities relationship not defined in model
                selectinload(Insight.evidence)
            )
            .where(Insight.content.ilike(f"%{search_term}%"))
            .order_by(desc(Insight.confidence_score))
            .limit(limit)
        )
        
        if run_id:
            query = query.where(Insight.run_id == run_id)
        
        result = await self.db.execute(query)
        return result.scalars().all()