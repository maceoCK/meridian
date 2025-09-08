"""Source data endpoints."""

import json
import logging
from typing import List, Optional, Dict, Any
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Query, Request, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from sqlalchemy.orm import selectinload
from app.models.source import SourceResult
from app.api.deps import get_db, get_current_api_key, CommonQueryParams, get_request_id
from app.schemas.base import MessageResponse
from app.services.source_manager import SourceManager
from app.services.embedding import EmbeddingService

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post(
    "/upload",
    response_model=dict,
    status_code=status.HTTP_201_CREATED,
    summary="Upload Source",
    description="Upload a new source document"
)
async def upload_source(
    file: UploadFile = File(...),
    name: Optional[str] = Query(None, description="Source name"),
    description: Optional[str] = Query(None, description="Source description"),
    metadata: Optional[str] = Query(None, description="JSON metadata"),
    request: Request = None,
    db: AsyncSession = Depends(get_db),
    api_key: str = Depends(get_current_api_key),
) -> dict:
    """Upload a new source document.
    
    Args:
        file: Uploaded file
        name: Optional source name (defaults to filename)
        description: Optional description
        metadata: Optional JSON metadata string
        request: Current request
        db: Database session
        api_key: Authenticated API key
        
    Returns:
        Created source information
        
    Raises:
        HTTPException: If upload fails or file type not supported
    """
    request_id = get_request_id(request)
    logger.info(f"Uploading source: {file.filename} (request_id: {request_id})")
    
    # Parse metadata if provided
    parsed_metadata = None
    if metadata:
        try:
            parsed_metadata = json.loads(metadata)
        except json.JSONDecodeError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid JSON in metadata field"
            )
    
    # Initialize source manager
    source_manager = SourceManager(db=db, embedding_service=EmbeddingService())
    
    # Upload and process source
    try:
        source = await source_manager.upload_source(
            file=file,
            name=name,
            description=description,
            metadata=parsed_metadata
        )
        
        return {
            "id": str(source.id),
            "name": source.name,
            "description": source.description,
            "source_type": source.source_type,
            "file_size": source.file_size,
            "created_at": source.created_at.isoformat(),
            "metadata": source.extra_metadata
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to upload source: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to upload source: {str(e)}"
        )


@router.get(
    "/",
    response_model=List[dict],
    summary="List Sources",
    description="List all source documents"
)
async def list_sources(
    common: CommonQueryParams = Depends(),
    source_type: Optional[str] = Query(None, description="Filter by source type"),
    db: AsyncSession = Depends(get_db),
    api_key: str = Depends(get_current_api_key),
) -> List[dict]:
    """List all source documents with pagination.
    
    Args:
        common: Common query parameters
        source_type: Optional type filter
        db: Database session
        api_key: Authenticated API key
        
    Returns:
        List of sources
    """
    logger.info(f"Listing sources: page={common.page}, size={common.size}")
    
    # Initialize source manager
    source_manager = SourceManager(db=db)
    
    # Calculate offset
    skip = (common.page - 1) * common.size
    
    # Get sources
    sources = await source_manager.list_sources(
        skip=skip,
        limit=common.size,
        source_type=source_type
    )
    
    return [
        {
            "id": str(source.id),
            "name": source.name,
            "description": source.description,
            "source_type": source.source_type,
            "file_size": source.file_size,
            "created_at": source.created_at.isoformat(),
            "updated_at": source.updated_at.isoformat(),
            "metadata": source.extra_metadata
        }
        for source in sources
    ]


@router.get(
    "/{source_id}",
    response_model=dict,
    summary="Get Source",
    description="Get a specific source by ID"
)
async def get_source(
    source_id: UUID,
    db: AsyncSession = Depends(get_db),
    api_key: str = Depends(get_current_api_key),
) -> dict:
    """Get a specific source by ID.
    
    Args:
        source_id: Source ID
        db: Database session
        api_key: Authenticated API key
        
    Returns:
        Source details
        
    Raises:
        HTTPException: If source not found
    """
    logger.info(f"Getting source: {source_id}")
    
    # Initialize source manager
    source_manager = SourceManager(db=db)
    
    # Get source
    source = await source_manager.get_source(str(source_id))
    
    if not source:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Source {source_id} not found"
        )
    
    return {
        "id": str(source.id),
        "name": source.name,
        "description": source.description,
        "source_type": source.source_type,
        "file_size": source.file_size,
        "file_hash": source.file_hash,
        "created_at": source.created_at.isoformat(),
        "updated_at": source.updated_at.isoformat(),
        "metadata": source.extra_metadata
    }


@router.get(
    "/{source_id}/content",
    response_model=dict,
    summary="Get Source Content",
    description="Get the processed content of a source"
)
async def get_source_content(
    source_id: UUID,
    db: AsyncSession = Depends(get_db),
    api_key: str = Depends(get_current_api_key),
) -> dict:
    """Get the processed content of a source.
    
    Args:
        source_id: Source ID
        db: Database session
        api_key: Authenticated API key
        
    Returns:
        Source content
        
    Raises:
        HTTPException: If source not found
    """
    logger.info(f"Getting source content: {source_id}")
    
    # Initialize source manager
    source_manager = SourceManager(db=db)
    
    # Get source content
    content = await source_manager.get_source_content(str(source_id))
    
    if not content:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Source {source_id} not found"
        )
    
    return content


@router.delete(
    "/{source_id}",
    response_model=MessageResponse,
    summary="Delete Source",
    description="Delete a source and its associated data"
)
async def delete_source(
    source_id: UUID,
    request: Request = None,
    db: AsyncSession = Depends(get_db),
    api_key: str = Depends(get_current_api_key),
) -> MessageResponse:
    """Delete a source and its associated data.
    
    Args:
        source_id: Source ID
        request: Current request
        db: Database session
        api_key: Authenticated API key
        
    Returns:
        Deletion confirmation
        
    Raises:
        HTTPException: If source not found or has associated runs
    """
    request_id = get_request_id(request)
    logger.info(f"Deleting source: {source_id} (request_id: {request_id})")
    
    # Initialize source manager
    source_manager = SourceManager(db=db)
    
    # Delete source
    deleted = await source_manager.delete_source(str(source_id))
    
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Source {source_id} not found"
        )
    
    return MessageResponse(
        message=f"Source {source_id} deleted successfully"
    )


@router.post(
    "/{source_id}/reprocess",
    response_model=dict,
    summary="Reprocess Source",
    description="Reprocess a source document"
)
async def reprocess_source(
    source_id: UUID,
    request: Request = None,
    db: AsyncSession = Depends(get_db),
    api_key: str = Depends(get_current_api_key),
) -> dict:
    """Reprocess a source document.
    
    Args:
        source_id: Source ID
        request: Current request
        db: Database session
        api_key: Authenticated API key
        
    Returns:
        Reprocessing status
        
    Raises:
        HTTPException: If source not found
    """
    request_id = get_request_id(request)
    logger.info(f"Reprocessing source: {source_id} (request_id: {request_id})")
    
    # Initialize source manager with embedding service
    source_manager = SourceManager(db=db, embedding_service=EmbeddingService())
    
    # Reprocess source
    source = await source_manager.reprocess_source(str(source_id))
    
    if not source:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Source {source_id} not found or could not be reprocessed"
        )
    
    return {
        "id": str(source.id),
        "name": source.name,
        "status": "reprocessed",
        "updated_at": source.updated_at.isoformat(),
        "message": "Source reprocessed successfully"
    }


@router.get(
    "/results/list",
    response_model=List[dict],
    summary="List Source Results",
    description="List stored web source results (fetched pages), optionally filtered by run"
)
async def list_source_results(
    common: CommonQueryParams = Depends(),
    run_id: Optional[UUID] = Query(None, description="Filter by run ID"),
    search: Optional[str] = Query(None, description="Search in content or source name"),
    db: AsyncSession = Depends(get_db),
    api_key: str = Depends(get_current_api_key),
) -> List[dict]:
    """List stored web source results with pagination and filters."""
    logger.info(
        f"Listing source results: page={common.page}, size={common.size}, run_id={run_id}"
    )
    query = select(SourceResult)
    conditions = []
    if run_id:
        conditions.append(SourceResult.run_id == str(run_id))
    if search:
        # Simple search on name and content
        from sqlalchemy import or_
        conditions.append(
            or_(
                SourceResult.source_name.ilike(f"%{search}%"),
                SourceResult.content.ilike(f"%{search}%")
            )
        )
    if conditions:
        from sqlalchemy import and_ as sa_and
        query = query.where(sa_and(*conditions))
    # Sort newest first
    query = query.order_by(desc(SourceResult.created_at))
    # Pagination
    offset = (common.page - 1) * common.size
    query = query.offset(offset).limit(common.size)
    result = await db.execute(query)
    rows = result.scalars().all()
    items: List[dict] = []
    for row in rows:
        url = None
        try:
            url = row.extra_metadata.get("url") if row.extra_metadata else None
        except Exception:
            url = None
        content_preview = (row.content or "")[:300]
        items.append({
            "id": str(row.id),
            "run_id": str(row.run_id),
            "source_type": row.source_type,
            "source_name": row.source_name,
            "url": url,
            "query": row.query,
            "word_count": (row.extra_metadata or {}).get("word_count"),
            "content_preview": content_preview,
            "created_at": row.created_at,
        })
    return items


@router.get(
    "/results/{result_id}",
    response_model=dict,
    summary="Get Source Result Detail",
    description="Get a single stored web source result with cleaned content"
)
async def get_source_result(
    result_id: UUID,
    db: AsyncSession = Depends(get_db),
    api_key: str = Depends(get_current_api_key),
) -> dict:
    """Fetch a single SourceResult including cleaned content preview."""
    result = await db.execute(
        select(SourceResult).where(SourceResult.id == str(result_id))
    )
    row = result.scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source result not found")
    url = None
    try:
        url = row.extra_metadata.get("url") if row.extra_metadata else None
    except Exception:
        url = None
    return {
        "id": str(row.id),
        "run_id": str(row.run_id),
        "source_type": row.source_type,
        "source_name": row.source_name,
        "url": url,
        "query": row.query,
        "word_count": (row.extra_metadata or {}).get("word_count"),
        "content": row.content,
        "created_at": row.created_at,
    }