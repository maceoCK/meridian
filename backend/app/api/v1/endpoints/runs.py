"""Run management endpoints."""

import os
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import redis.asyncio as redis

from app.api.v1.dependencies import get_db, get_redis, verify_api_key, PaginationParams
from app.api.v1.schemas.runs import (
    CreateRunRequest,
    RunResponse,
    RunStatusResponse,
    RunListResponse,
    RunStatus,
    RunOptions
)
from app.services.run_manager import RunManager
from app.services.search import SearchConfig
from app.services.llm import LLMConfig
from app.models.run import Run
from app.core.config import settings

router = APIRouter()


@router.post("/", response_model=RunResponse, status_code=status.HTTP_201_CREATED)
async def create_run(
    request: CreateRunRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(get_redis),
    api_key: str = Depends(verify_api_key)
) -> RunResponse:
    """
    Create a new analysis run.
    
    This endpoint creates a new run and starts processing in the background.
    """
    # Configure services
    search_config = SearchConfig(
        api_key=os.getenv("TAVILY_API_KEY"),
        api_url=os.getenv("TAVILY_API_URL", "https://api.tavily.com")
    )
    
    llm_config = LLMConfig(
        api_key=os.getenv("OPENROUTER_API_KEY"),
        model=os.getenv("LLM_DEFAULT_MODEL", "anthropic/claude-3-haiku"),
        temperature=0.3,
        max_tokens=1000
    )
    
    # Create run manager
    run_manager = RunManager(
        db=db,
        redis_client=redis_client,
        search_config=search_config,
        llm_config=llm_config
    )
    
    # Create run
    run = await run_manager.create_run(
        prompt=request.prompt,
        search_query=request.search_query,
        options=request.options,
        metadata=request.metadata
    )
    
    return RunResponse(
        run_id=run.id,
        status=RunStatus(run.status),
        created_at=run.created_at,
        updated_at=run.updated_at,
        prompt=run.input_parameters["prompt"],
        search_query=run.input_parameters.get("search_query"),
        options=RunOptions(**run.input_parameters["options"]),
        metadata=run.extra_metadata
    )


@router.get("/{run_id}", response_model=RunResponse)
async def get_run(
    run_id: str,
    db: AsyncSession = Depends(get_db),
    api_key: str = Depends(verify_api_key)
) -> RunResponse:
    """Get run details by ID."""
    result = await db.execute(
        select(Run).where(Run.id == run_id)
    )
    run = result.scalar_one_or_none()
    
    if not run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Run {run_id} not found"
        )
    
    return RunResponse(
        run_id=run.id,
        status=RunStatus(run.status),
        created_at=run.created_at,
        updated_at=run.updated_at,
        prompt=run.input_parameters.get("prompt", ""),
        search_query=run.input_parameters.get("search_query"),
        options=RunOptions(**run.input_parameters.get("options", {})),
        metadata=run.extra_metadata,
        error=run.error_message
    )


@router.get("/{run_id}/status", response_model=RunStatusResponse)
async def get_run_status(
    run_id: str,
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(get_redis),
    api_key: str = Depends(verify_api_key)
) -> RunStatusResponse:
    """Get detailed run status including stages."""
    run_manager = RunManager(db=db, redis_client=redis_client)
    run_status = await run_manager.get_run_status(run_id)
    
    if not run_status:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Run {run_id} not found"
        )
    
    return RunStatusResponse(**run_status)


@router.delete("/{run_id}", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_run(
    run_id: str,
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(get_redis),
    api_key: str = Depends(verify_api_key)
) -> None:
    """Cancel a running analysis."""
    run_manager = RunManager(db=db, redis_client=redis_client)
    cancelled = await run_manager.cancel_run(run_id)
    
    if not cancelled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Run {run_id} cannot be cancelled"
        )


@router.get("/", response_model=RunListResponse)
async def list_runs(
    pagination: PaginationParams = Depends(),
    status: Optional[RunStatus] = None,
    db: AsyncSession = Depends(get_db),
    api_key: str = Depends(verify_api_key)
) -> RunListResponse:
    """List all runs with optional filtering."""
    # Build query
    query = select(Run)
    
    if status:
        query = query.where(Run.status == status.value)
    
    # Get total count
    from sqlalchemy import func
    count_query = select(func.count()).select_from(Run)
    if status:
        count_query = count_query.where(Run.status == status.value)
    count_result = await db.execute(count_query)
    total = count_result.scalar()
    
    # Apply pagination
    query = query.offset(pagination.offset).limit(pagination.limit)
    query = query.order_by(Run.created_at.desc())
    
    # Execute query
    result = await db.execute(query)
    runs = result.scalars().all()
    
    # Convert to response
    run_responses = [
        RunResponse(
            run_id=run.id,
            status=RunStatus(run.status),
            created_at=run.created_at,
            updated_at=run.updated_at,
            prompt=run.input_parameters.get("prompt", ""),
            search_query=run.input_parameters.get("search_query"),
            options=RunOptions(**run.input_parameters.get("options", {})),
            metadata=run.extra_metadata,
            error=run.error_message
        )
        for run in runs
    ]
    
    return RunListResponse(
        runs=run_responses,
        total=total,
        page=pagination.page,
        pages=(total + pagination.limit - 1) // pagination.limit
    )