"""Insight query endpoints."""

import logging
from typing import List, Optional
from uuid import UUID
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from sqlalchemy.orm import Session
from app.api.deps import get_db, get_current_api_key, CommonQueryParams, get_request_id
from app.schemas.insight import (
    InsightCreate,
    InsightUpdate,
    InsightResponse,
    InsightQuery,
    InsightListResponse
)
from app.schemas.base import MessageResponse

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post(
    "/search",
    response_model=List[InsightResponse],
    summary="Search Insights",
    description="Search insights using semantic search"
)
async def search_insights(
    search_query: InsightQuery,
    db: Session = Depends(get_db),
    api_key: str = Depends(get_current_api_key),
) -> List[InsightResponse]:
    """Search insights using semantic or keyword search.
    
    Args:
        search_query: Search parameters
        db: Database session
        api_key: Authenticated API key
        
    Returns:
        List of matching insights with similarity scores
    """
    logger.info(f"Searching insights: query='{search_query.query}', semantic={search_query.use_semantic}")
    
    # Use InsightQueryService for search
    from app.services.insight_query import InsightQueryService
    
    service = InsightQueryService(db)
    
    # Build filters
    from app.api.v1.schemas.insights import InsightFilterRequest
    filters = InsightFilterRequest(
        search=search_query.query,
        run_ids=search_query.run_ids,
        min_confidence=search_query.min_confidence,
        types=search_query.insight_types
    )
    
    # Query insights
    insights, total = await service.query_insights(
        filters=filters,
        limit=search_query.limit
    )
    
    # Convert to response format
    return [
        InsightResponse(
            id=str(insight.id),
            run_id=str(insight.run_id),
            source_id=UUID(insight.extra_metadata.get("source_id")) if insight.extra_metadata and insight.extra_metadata.get("source_id") else None,
            prompt_id=UUID(insight.extra_metadata.get("prompt_id")) if insight.extra_metadata and insight.extra_metadata.get("prompt_id") else None,
            insight_type=insight.insight_type,
            title=insight.title,
            content=insight.content,
            confidence_score=insight.confidence_score,
            metadata=insight.extra_metadata or {},
            entities=insight.tags or [],
            is_validated=insight.extra_metadata.get("is_validated", False) if insight.extra_metadata else False,
            validation_notes=insight.extra_metadata.get("validation_notes") if insight.extra_metadata else None,
            created_at=insight.created_at,
            updated_at=insight.updated_at
        )
        for insight in insights
    ]


@router.get(
    "/",
    response_model=InsightListResponse,
    summary="List Insights",
    description="List all insights with optional filtering"
)
async def list_insights(
    common: CommonQueryParams = Depends(),
    run_id: Optional[UUID] = Query(None, description="Filter by run ID"),
    source_id: Optional[UUID] = Query(None, description="Filter by source ID"),
    insight_type: Optional[str] = Query(None, description="Filter by insight type"),
    min_confidence: Optional[float] = Query(None, ge=0.0, le=1.0, description="Minimum confidence score"),
    validated_only: bool = Query(False, description="Only show validated insights"),
    db: Session = Depends(get_db),
    api_key: str = Depends(get_current_api_key),
) -> InsightListResponse:
    """List all insights with pagination and filtering.
    
    Args:
        common: Common query parameters
        run_id: Optional run ID filter
        source_id: Optional source ID filter
        insight_type: Optional type filter
        min_confidence: Minimum confidence score
        validated_only: Only return validated insights
        db: Database session
        api_key: Authenticated API key
        
    Returns:
        Paginated list of insights
    """
    logger.info(
        f"Listing insights: page={common.page}, size={common.size}, "
        f"run_id={run_id}, type={insight_type}"
    )
    
    # Use InsightQueryService for listing
    from app.services.insight_query import InsightQueryService
    from app.api.v1.schemas.insights import InsightFilterRequest
    
    service = InsightQueryService(db)
    
    # Build filters
    filters = InsightFilterRequest(
        run_id=str(run_id) if run_id else None,
        min_confidence=min_confidence
    )
    
    if insight_type:
        filters.types = [insight_type]
    
    # Query insights
    insights, total = await service.query_insights(
        filters=filters,
        page=common.page,
        limit=common.size,
        sort_by=common.sort_by,
        sort_order="desc" if common.sort_desc else "asc"
    )
    
    # Convert to response format
    items = [
        InsightResponse(
            id=str(insight.id),
            run_id=str(insight.run_id),
            source_id=UUID(insight.extra_metadata.get("source_id")) if insight.extra_metadata and insight.extra_metadata.get("source_id") else None,
            prompt_id=UUID(insight.extra_metadata.get("prompt_id")) if insight.extra_metadata and insight.extra_metadata.get("prompt_id") else None,
            insight_type=insight.insight_type,
            title=insight.title,
            content=insight.content,
            confidence_score=insight.confidence_score,
            metadata=insight.extra_metadata or {},
            entities=insight.tags or [],
            is_validated=insight.extra_metadata.get("is_validated", False) if insight.extra_metadata else False,
            validation_notes=insight.extra_metadata.get("validation_notes") if insight.extra_metadata else None,
            created_at=insight.created_at,
            updated_at=insight.updated_at
        )
        for insight in insights
    ]
    
    pages = (total + common.size - 1) // common.size
    
    return InsightListResponse(
        items=items,
        total=total,
        page=common.page,
        size=common.size,
        pages=pages
    )


@router.get(
    "/{insight_id}",
    response_model=InsightResponse,
    summary="Get Insight",
    description="Get a specific insight by ID"
)
async def get_insight(
    insight_id: UUID,
    db: Session = Depends(get_db),
    api_key: str = Depends(get_current_api_key),
) -> InsightResponse:
    """Get a specific insight by ID.
    
    Args:
        insight_id: Insight ID
        db: Database session
        api_key: Authenticated API key
        
    Returns:
        Insight details
        
    Raises:
        HTTPException: If insight not found
    """
    logger.info(f"Getting insight: {insight_id}")
    
    # Use InsightQueryService
    from app.services.insight_query import InsightQueryService
    
    service = InsightQueryService(db)
    insight = await service.get_insight(str(insight_id))
    
    if not insight:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Insight {insight_id} not found"
        )
    
    return InsightResponse(
        id=str(insight.id),
        run_id=str(insight.run_id),
        source_id=insight.extra_metadata.get("source_id") if insight.extra_metadata else None,
        prompt_id=insight.extra_metadata.get("prompt_id") if insight.extra_metadata else None,
        insight_type=insight.insight_type,
        title=insight.title,
        content=insight.content,
        confidence_score=insight.confidence_score,
        metadata=insight.extra_metadata or {},
        entities=insight.tags or [],
        is_validated=insight.extra_metadata.get("is_validated", False) if insight.extra_metadata else False,
        validation_notes=insight.extra_metadata.get("validation_notes") if insight.extra_metadata else None,
        created_at=insight.created_at,
        updated_at=insight.updated_at
    )


@router.patch(
    "/{insight_id}",
    response_model=InsightResponse,
    summary="Update Insight",
    description="Update an insight's properties"
)
async def update_insight(
    insight_id: UUID,
    insight_update: InsightUpdate,
    request: Request,
    db: Session = Depends(get_db),
    api_key: str = Depends(get_current_api_key),
) -> InsightResponse:
    """Update an insight's properties.
    
    Args:
        insight_id: Insight ID
        insight_update: Update data
        request: Current request
        db: Database session
        api_key: Authenticated API key
        
    Returns:
        Updated insight
        
    Raises:
        HTTPException: If insight not found or update fails
    """
    request_id = get_request_id(request)
    logger.info(f"Updating insight: {insight_id} (request_id: {request_id})")
    
    # Update insight
    from app.services.insight_query import InsightQueryService
    
    service = InsightQueryService(db)
    
    # Get existing insight first
    insight = await service.get_insight(str(insight_id))
    if not insight:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Insight {insight_id} not found"
        )
    
    # Apply updates
    update_dict = insight_update.dict(exclude_unset=True)
    for key, value in update_dict.items():
        if hasattr(insight, key):
            setattr(insight, key, value)
    
    insight.updated_at = datetime.utcnow()
    
    # Save changes
    await db.commit()
    await db.refresh(insight)
    
    logger.info(f"Updated insight {insight_id}")
    
    return InsightResponse(
        id=str(insight.id),
        run_id=str(insight.run_id),
        source_id=insight.extra_metadata.get("source_id") if insight.extra_metadata else None,
        prompt_id=insight.extra_metadata.get("prompt_id") if insight.extra_metadata else None,
        insight_type=insight.insight_type,
        title=insight.title,
        content=insight.content,
        confidence_score=insight.confidence_score,
        metadata=insight.extra_metadata or {},
        entities=insight.tags or [],
        is_validated=insight.extra_metadata.get("is_validated", False) if insight.extra_metadata else False,
        validation_notes=insight.extra_metadata.get("validation_notes") if insight.extra_metadata else None,
        created_at=insight.created_at,
        updated_at=insight.updated_at
    )


@router.delete(
    "/{insight_id}",
    response_model=MessageResponse,
    summary="Delete Insight",
    description="Delete an insight"
)
async def delete_insight(
    insight_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    api_key: str = Depends(get_current_api_key),
) -> MessageResponse:
    """Delete an insight.
    
    Args:
        insight_id: Insight ID
        request: Current request
        db: Database session
        api_key: Authenticated API key
        
    Returns:
        Deletion confirmation
        
    Raises:
        HTTPException: If insight not found or deletion fails
    """
    request_id = get_request_id(request)
    logger.info(f"Deleting insight: {insight_id} (request_id: {request_id})")
    
    # Delete insight
    from app.services.insight_query import InsightQueryService
    
    service = InsightQueryService(db)
    
    # Get existing insight
    insight = await service.get_insight(str(insight_id))
    if not insight:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Insight {insight_id} not found"
        )
    
    # Delete from database
    await db.delete(insight)
    await db.commit()
    
    logger.info(f"Deleted insight {insight_id}")
    
    return MessageResponse(
        message=f"Insight {insight_id} deleted successfully"
    )


@router.post(
    "/{insight_id}/validate",
    response_model=InsightResponse,
    summary="Validate Insight",
    description="Mark an insight as validated"
)
async def validate_insight(
    insight_id: UUID,
    validation_notes: Optional[str] = Query(None, description="Validation notes"),
    request: Request = None,
    db: Session = Depends(get_db),
    api_key: str = Depends(get_current_api_key),
) -> InsightResponse:
    """Mark an insight as validated.
    
    Args:
        insight_id: Insight ID
        validation_notes: Optional validation notes
        request: Current request
        db: Database session
        api_key: Authenticated API key
        
    Returns:
        Updated insight with validation status
        
    Raises:
        HTTPException: If insight not found
    """
    request_id = get_request_id(request)
    logger.info(f"Validating insight: {insight_id} (request_id: {request_id})")
    
    # Validate insight
    from app.services.insight_query import InsightQueryService
    
    service = InsightQueryService(db)
    
    # Get existing insight
    insight = await service.get_insight(str(insight_id))
    if not insight:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Insight {insight_id} not found"
        )
    
    # Update validation status
    insight.is_validated = True
    insight.validation_notes = validation_notes
    insight.validated_at = datetime.utcnow()
    insight.updated_at = datetime.utcnow()
    
    # Save changes
    await db.commit()
    await db.refresh(insight)
    
    logger.info(f"Validated insight {insight_id}")
    
    return InsightResponse(
        id=str(insight.id),
        run_id=str(insight.run_id),
        source_id=insight.extra_metadata.get("source_id") if insight.extra_metadata else None,
        prompt_id=insight.extra_metadata.get("prompt_id") if insight.extra_metadata else None,
        insight_type=insight.insight_type,
        title=insight.title,
        content=insight.content,
        confidence_score=insight.confidence_score,
        metadata=insight.extra_metadata or {},
        entities=insight.tags or [],
        is_validated=getattr(insight, "is_validated", insight.extra_metadata.get("is_validated", False) if insight.extra_metadata else False),
        validation_notes=getattr(insight, "validation_notes", insight.extra_metadata.get("validation_notes") if insight.extra_metadata else None),
        created_at=insight.created_at,
        updated_at=insight.updated_at
    )


@router.get(
    "/similar/{insight_id}",
    response_model=List[InsightResponse],
    summary="Find Similar Insights",
    description="Find insights similar to a given insight"
)
async def find_similar_insights(
    insight_id: UUID,
    limit: int = Query(10, ge=1, le=100, description="Maximum results to return"),
    min_similarity: float = Query(0.7, ge=0.0, le=1.0, description="Minimum similarity score"),
    db: Session = Depends(get_db),
    api_key: str = Depends(get_current_api_key),
) -> List[InsightResponse]:
    """Find insights similar to a given insight.
    
    Args:
        insight_id: Source insight ID
        limit: Maximum number of results
        min_similarity: Minimum similarity threshold
        db: Database session
        api_key: Authenticated API key
        
    Returns:
        List of similar insights with similarity scores
        
    Raises:
        HTTPException: If insight not found
    """
    logger.info(f"Finding similar insights to: {insight_id}, limit={limit}")
    
    # Find similar insights
    from app.services.insight_query import InsightQueryService
    
    service = InsightQueryService(db)
    
    # Get source insight
    source_insight = await service.get_insight(str(insight_id))
    if not source_insight:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Insight {insight_id} not found"
        )
    
    # Search for similar content
    similar_insights = await service.search_insights(
        search_term=source_insight.content[:100],  # Use first 100 chars
        limit=limit
    )
    
    # Filter out the source insight and apply similarity threshold
    results = []
    for insight in similar_insights:
        if str(insight.id) != str(insight_id):
            # Calculate simple similarity score based on confidence
            similarity = insight.confidence_score * 0.8  # Simplified
            if similarity >= min_similarity:
                results.append(
                    InsightResponse(
                        id=str(insight.id),
                        run_id=str(insight.run_id),
                        source_id=insight.extra_metadata.get("source_id") if insight.extra_metadata else None,
                        prompt_id=insight.extra_metadata.get("prompt_id") if insight.extra_metadata else None,
                        insight_type=insight.insight_type,
                        title=insight.title,
                        content=insight.content,
                        confidence_score=insight.confidence_score,
                        metadata=insight.extra_metadata or {},
                        entities=insight.tags or [],
                        is_validated=insight.extra_metadata.get("is_validated", False) if insight.extra_metadata else False,
                        validation_notes=insight.extra_metadata.get("validation_notes") if insight.extra_metadata else None,
                        similarity_score=similarity,
                        created_at=insight.created_at,
                        updated_at=insight.updated_at
                    )
                )
    
    return results[:limit]