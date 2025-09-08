"""Run management service for orchestrating analysis pipelines."""

import asyncio
import json
import logging
from datetime import datetime
from typing import Dict, Any, Optional, List
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
import redis.asyncio as redis

from app.models.run import Run
from app.models.insight import Insight
from app.models.source import SourceResult
from app.services.search import SearchProviderFactory, SearchConfig
from app.services.fetcher import ContentFetcher
from app.services.cleaner import ContentCleaner
from app.services.analysis import AnalysisPipeline
from app.services.llm import LLMConfig
from app.api.v1.schemas.runs import RunStatus, RunStage, RunOptions

logger = logging.getLogger(__name__)


class RunManager:
    """Manages analysis runs and coordinates pipeline execution."""
    
    def __init__(
        self,
        db: AsyncSession,
        redis_client: Optional[redis.Redis] = None,
        search_config: Optional[SearchConfig] = None,
        llm_config: Optional[LLMConfig] = None
    ):
        """
        Initialize run manager.
        
        Args:
            db: Database session
            redis_client: Redis client for status updates
            search_config: Search provider configuration
            llm_config: LLM configuration
        """
        self.db = db
        self.redis = redis_client
        self.search_config = search_config
        self.llm_config = llm_config
        
        # Initialize services
        self.fetcher = ContentFetcher(respect_robots=True)
        self.cleaner = ContentCleaner(check_quality=True)
        
        # Track active runs
        self.active_runs: Dict[str, asyncio.Task] = {}
    
    async def create_run(
        self,
        prompt: str,
        search_query: Optional[str] = None,
        options: Optional[RunOptions] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Run:
        """
        Create a new analysis run.
        
        Args:
            prompt: Analysis prompt
            search_query: Optional search query override
            options: Run options
            metadata: Additional metadata
            
        Returns:
            Created run object
        """
        # Generate run ID
        run_id = str(uuid4())
        
        # Use prompt as search query if not provided
        if not search_query:
            search_query = prompt[:100]  # Limit search query length
        
        # Default options
        if not options:
            options = RunOptions()
        
        # Create run in database
        run = Run(
            id=run_id,
            workflow_name="analysis_pipeline",
            workflow_version="1.0.0",
            status=RunStatus.QUEUED.value,
            input_parameters={
                "prompt": prompt,
                "search_query": search_query,
                "options": options.model_dump()
            },
            extra_metadata=metadata or {}
        )
        
        self.db.add(run)
        await self.db.commit()
        await self.db.refresh(run)
        
        # Start processing in background
        task = asyncio.create_task(self._process_run(run_id))
        self.active_runs[run_id] = task
        
        # Publish initial status
        await self._publish_status(run_id, RunStatus.QUEUED, 0, "Run created")
        
        return run
    
    async def get_run(self, run_id: str) -> Optional[Run]:
        """Get run by ID."""
        result = await self.db.execute(
            select(Run).where(Run.id == run_id)
        )
        return result.scalar_one_or_none()
    
    async def get_run_status(self, run_id: str) -> Dict[str, Any]:
        """
        Get detailed run status.
        
        Args:
            run_id: Run ID
            
        Returns:
            Detailed status information
        """
        # Get run from database
        result = await self.db.execute(
            select(Run).where(Run.id == run_id)
        )
        run = result.scalar_one_or_none()
        if not run:
            return None
        
        # Get stage statuses from Redis if available
        stages = []
        if self.redis:
            stages_data = await self.redis.get(f"run:{run_id}:stages")
            if stages_data:
                stages = json.loads(stages_data)
        
        # Get counts
        from sqlalchemy import func
        from app.models.source import SourceResult
        
        insights_count = await self.db.scalar(
            select(func.count()).select_from(Insight).where(Insight.run_id == run_id)
        )
        
        sources_count = await self.db.scalar(
            select(func.count()).select_from(SourceResult).where(SourceResult.run_id == run_id)
        )
        
        return {
            "run_id": run_id,
            "status": run.status,
            "progress": run.extra_metadata.get("progress", 0) if run.extra_metadata else 0,
            "stages": stages,
            "insights_count": insights_count or 0,
            "sources_count": sources_count or 0,
            "error": run.error_message,
            "created_at": run.created_at,
            "updated_at": run.updated_at
        }
    
    async def cancel_run(self, run_id: str) -> bool:
        """
        Cancel a running analysis.
        
        Args:
            run_id: Run ID
            
        Returns:
            True if cancelled, False if not found or already complete
        """
        # Check if run exists
        run = await self.get_run(run_id)
        if not run:
            return False
        
        # Check if already complete
        if run.status in [RunStatus.COMPLETED.value, RunStatus.FAILED.value, RunStatus.CANCELLED.value]:
            return False
        
        # Cancel the task
        if run_id in self.active_runs:
            task = self.active_runs[run_id]
            task.cancel()
            del self.active_runs[run_id]
        
        # Update database
        run.status = RunStatus.CANCELLED.value
        run.error_message = "Run cancelled by user"
        await self.db.commit()
        
        # Publish status
        await self._publish_status(run_id, RunStatus.CANCELLED, 0, "Run cancelled")
        
        return True
    
    async def _process_run(self, run_id: str):
        """
        Process an analysis run through the pipeline.
        
        Args:
            run_id: Run ID
        """
        # Import here to avoid circular dependency
        from app.db.session import async_session
        from app.api.v1.dependencies import get_redis_pool
        import redis.asyncio as redis
        
        # Create a new Redis connection for the background task
        redis_client = None
        try:
            redis_pool = await get_redis_pool()
            redis_client = redis.Redis(connection_pool=redis_pool)
            # Store the redis client for this task
            self.redis = redis_client
        except Exception as e:
            logger.warning(f"Could not connect to Redis: {e}")
            self.redis = None
        
        # Create a new session for the background task
        async with async_session() as db:
            try:
                # Get run details
                result = await db.execute(
                    select(Run).where(Run.id == run_id)
                )
                run = result.scalar_one_or_none()
                if not run:
                    logger.error(f"Run {run_id} not found")
                    return
                
                # Update status to processing
                run.status = RunStatus.PROCESSING.value
                await db.commit()
                
                # Extract parameters
                prompt = run.input_parameters["prompt"]
                search_query = run.input_parameters["search_query"]
                options = RunOptions(**run.input_parameters["options"])
                
                # Stage 1: Search
                await self._update_stage(run_id, RunStage.SEARCH, RunStatus.PROCESSING, 0, "Searching...")
                search_results = await self._search(search_query, options.max_sources)
                await self._update_stage(run_id, RunStage.SEARCH, RunStatus.COMPLETED, 1, f"Found {len(search_results)} results")
            
                # Stage 2: Fetch
                await self._update_stage(run_id, RunStage.FETCH, RunStatus.PROCESSING, 0, "Fetching content...")
                urls = [r.url for r in search_results]
                fetch_results = await self.fetcher.fetch_batch(urls)
                successful_fetches = [f for f in fetch_results if not f.error]
                await self._update_stage(run_id, RunStage.FETCH, RunStatus.COMPLETED, 1, f"Fetched {len(successful_fetches)} pages")
            
                # Stage 3: Clean
                await self._update_stage(run_id, RunStage.CLEAN, RunStatus.PROCESSING, 0, "Cleaning content...")
                cleaned_contents = []
                for fetch_result in successful_fetches:
                    if fetch_result.content:
                        cleaned = self.cleaner.clean(
                            fetch_result.content,
                            fetch_result.url,
                            fetch_result.content_type
                        )
                        if cleaned.is_valid:
                            cleaned_contents.append({
                                "text": cleaned.clean_text[:4000],
                                "url": fetch_result.url,
                                "source_id": fetch_result.url,
                                "metadata": {
                                    "title": cleaned.metadata.get("title", "") if cleaned.metadata else "",
                                    "word_count": cleaned.word_count
                                }
                            })
                await self._update_stage(run_id, RunStage.CLEAN, RunStatus.COMPLETED, 1, f"Cleaned {len(cleaned_contents)} pages")
            
                # Persist cleaned sources as SourceResult records
                try:
                    import hashlib
                    for cleaned in cleaned_contents:
                        text = cleaned.get("text", "")
                        if not text:
                            continue
                        content_hash = hashlib.sha256(text.encode()).hexdigest()
                        source_meta = cleaned.get("metadata", {}) or {}
                        # Create and add SourceResult linked to this run
                        source_record = SourceResult(
                            run_id=run_id,
                            source_type="web",
                            source_name=source_meta.get("title") or cleaned.get("url") or "web",
                            query=search_query,
                            content=text,
                            content_hash=content_hash,
                            extra_metadata={
                                "url": cleaned.get("url"),
                                "word_count": source_meta.get("word_count"),
                                "source_id": cleaned.get("source_id"),
                            },
                            relevance_score=None,
                        )
                        db.add(source_record)
                        # Flush each row to avoid insertmanyvalues/sentinel UUID mismatch
                        await db.flush()
                except Exception as e:
                    logger.warning(f"Failed to persist cleaned sources for run {run_id}: {e}")
                    # Clear broken transaction so pipeline can continue
                    try:
                        await db.rollback()
                    except Exception:
                        pass

                # Stage 4: Analysis
                await self._update_stage(run_id, RunStage.ANALYSIS, RunStatus.PROCESSING, 0, "Analyzing content...")
                
                # Initialize analysis pipeline
                pipeline = AnalysisPipeline(
                    llm_config=self.llm_config,
                    use_spacy=False,  # Keep simple for now
                    use_embeddings=False,
                    confidence_threshold=options.confidence_threshold,
                    similarity_threshold=options.similarity_threshold
                )
                
                # Run analysis
                result = await pipeline.analyze(
                    contents=cleaned_contents,
                    merge_similar=options.merge_similar,
                    cluster_insights=options.cluster_insights,
                    extract_entities=options.extract_entities,
                    calculate_confidence=options.calculate_confidence
                )
                
                await self._update_stage(run_id, RunStage.ANALYSIS, RunStatus.COMPLETED, 1, f"Extracted {len(result.insights)} insights")
            
                # Stage 5: Save results
                await self._update_stage(run_id, RunStage.AGGREGATION, RunStatus.PROCESSING, 0, "Saving results...")
                
                # Save insights to database
                for insight_data in result.insights:
                    insight = Insight(
                        run_id=run_id,
                        title=insight_data.content[:100],  # Use first 100 chars as title
                        content=insight_data.content,
                        insight_type=insight_data.type.value,
                        content_hash=str(hash(insight_data.content)),  # Simple hash for now
                        confidence_score=insight_data.confidence_score,
                        importance_score=insight_data.importance_score,
                        tags=[],  # Add tags if needed
                        extra_metadata={
                            "entities": [e.text for e in insight_data.entities],
                            "evidence_count": len(insight_data.evidence)
                        }
                    )
                    db.add(insight)
                    # Flush each insert to avoid batch insert sentinel mismatches with UUIDs
                    await db.flush()
            
                # Update run with results
                run.status = RunStatus.COMPLETED.value
                run.output_data = {
                    "summary": result.summary,
                    "total_insights": len(result.insights),
                    "total_sources": result.total_sources,
                    "processing_time": result.processing_time,
                    "total_cost": result.total_cost
                }
                run.total_cost = result.total_cost
                # Update progress to 100%
                if not run.extra_metadata:
                    run.extra_metadata = {}
                run.extra_metadata["progress"] = 1.0
                
                await db.commit()
                await self._update_stage(run_id, RunStage.AGGREGATION, RunStatus.COMPLETED, 1, "Analysis complete")
                
                # Publish completion
                await self._publish_status(run_id, RunStatus.COMPLETED, 1, "Analysis complete")
                
                # Cleanup
                await pipeline.close()
            
            except asyncio.CancelledError:
                logger.info(f"Run {run_id} cancelled")
                raise
            except Exception as e:
                logger.error(f"Error processing run {run_id}: {e}", exc_info=True)
                
                # Update run status
                # Ensure the failed transaction is cleared before proceeding
                await db.rollback()
                result = await db.execute(
                    select(Run).where(Run.id == run_id)
                )
                run = result.scalar_one_or_none()
                if run:
                    run.status = RunStatus.FAILED.value
                    run.error_message = str(e)
                    await db.commit()
                
                # Publish error
                await self._publish_status(run_id, RunStatus.FAILED, 0, str(e))
            finally:
                # Remove from active runs
                if run_id in self.active_runs:
                    del self.active_runs[run_id]
                # Close Redis connection
                if redis_client:
                    await redis_client.close()
    
    async def _search(self, query: str, max_results: int) -> List[Any]:
        """Perform web search."""
        if not self.search_config:
            raise ValueError("Search configuration not provided")
        
        search_provider = SearchProviderFactory.create("tavily", self.search_config)
        results = await search_provider.search(query, max_results=max_results)
        await search_provider.client.aclose()
        return results
    
    async def _update_stage(
        self,
        run_id: str,
        stage: RunStage,
        status: RunStatus,
        progress: float,
        message: str
    ):
        """Update stage status."""
        # Update progress in database
        from app.db.session import async_session
        async with async_session() as db:
            result = await db.execute(
                select(Run).where(Run.id == run_id)
            )
            run = result.scalar_one_or_none()
            if run:
                if not run.extra_metadata:
                    run.extra_metadata = {}
                # Calculate overall progress based on stages
                stage_weights = {
                    RunStage.SEARCH: 0.2,
                    RunStage.FETCH: 0.2,
                    RunStage.CLEAN: 0.2,
                    RunStage.ANALYSIS: 0.3,
                    RunStage.AGGREGATION: 0.1
                }
                # Calculate cumulative progress based on completed stages
                cumulative = 0
                for s, w in stage_weights.items():
                    if s.value < stage.value:
                        cumulative += w
                    elif s == stage:
                        cumulative += w * progress
                        break
                run.extra_metadata["progress"] = cumulative
                await db.commit()
        
        if self.redis:
            # Get existing stages
            stages_data = await self.redis.get(f"run:{run_id}:stages")
            stages = json.loads(stages_data) if stages_data else []
            
            # Update or add stage
            stage_found = False
            for s in stages:
                if s["stage"] == stage.value:
                    s["status"] = status.value
                    s["progress"] = progress
                    s["message"] = message
                    if status == RunStatus.PROCESSING and not s.get("started_at"):
                        s["started_at"] = datetime.now().isoformat()
                    elif status == RunStatus.COMPLETED:
                        s["completed_at"] = datetime.now().isoformat()
                    stage_found = True
                    break
            
            if not stage_found:
                stages.append({
                    "stage": stage.value,
                    "status": status.value,
                    "progress": progress,
                    "message": message,
                    "started_at": datetime.now().isoformat() if status == RunStatus.PROCESSING else None,
                    "completed_at": datetime.now().isoformat() if status == RunStatus.COMPLETED else None
                })
            
            # Save stages
            await self.redis.set(f"run:{run_id}:stages", json.dumps(stages))
            
            # Calculate overall progress
            total_progress = sum(s["progress"] for s in stages) / 5  # 5 stages total
            
            # Publish to pubsub
            await self._publish_status(run_id, status, total_progress, message)
    
    async def _publish_status(
        self,
        run_id: str,
        status: RunStatus,
        progress: float,
        message: str
    ):
        """Publish status update to Redis pubsub."""
        if self.redis:
            update = {
                "run_id": run_id,
                "status": status.value,
                "progress": progress,
                "message": message,
                "timestamp": datetime.now().isoformat()
            }
            await self.redis.publish(f"run:{run_id}:status", json.dumps(update))
    
    async def cleanup(self):
        """Cleanup resources."""
        # Cancel all active runs
        for task in self.active_runs.values():
            task.cancel()
        
        # Wait for cancellation
        if self.active_runs:
            await asyncio.gather(*self.active_runs.values(), return_exceptions=True)
        
        # Close fetcher
        await self.fetcher.close()