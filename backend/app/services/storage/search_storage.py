"""
Main storage service for search results
"""
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional, Dict, Any
from uuid import uuid4
from sqlalchemy import select, and_, or_, func, desc
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.models import SourceResult, PromptRun, Embedding
from app.db.base import get_db
from .cache import ResultCache

logger = logging.getLogger(__name__)


@dataclass
class StorageResult:
    """Result of storage operation"""
    success: bool
    stored_count: int
    duplicate_count: int
    error_count: int
    errors: List[str]
    storage_time_ms: float


class SearchStorage:
    """
    Storage service for search results and processed content.
    """
    
    def __init__(
        self,
        db_session: Optional[Session] = None,
        use_cache: bool = True,
        cache_ttl: int = 3600,
        batch_size: int = 100
    ):
        """
        Initialize storage service.
        
        Args:
            db_session: Database session
            use_cache: Whether to use Redis cache
            cache_ttl: Cache TTL in seconds
            batch_size: Batch size for bulk operations
        """
        self.db_session = db_session
        self.batch_size = batch_size
        
        # Initialize cache
        self.cache = None
        if use_cache:
            try:
                self.cache = ResultCache(ttl_seconds=cache_ttl)
            except Exception as e:
                logger.error(f"Failed to initialize cache: {e}")
                self.cache = None
        
        # Statistics
        self.stats = {
            "total_stored": 0,
            "duplicates_skipped": 0,
            "errors": 0,
        }
    
    def store_search_results(
        self,
        prompt_run_id: str,
        search_results: List[Dict[str, Any]],
        cleaned_content: Optional[List[Dict[str, Any]]] = None
    ) -> StorageResult:
        """
        Store search results to database.
        
        Args:
            prompt_run_id: ID of the prompt run
            search_results: List of search results
            cleaned_content: Optional cleaned content for each result
            
        Returns:
            StorageResult with operation details
        """
        start_time = datetime.now()
        stored_count = 0
        duplicate_count = 0
        error_count = 0
        errors = []
        
        # Get or create session
        if self.db_session:
            db = self.db_session
        else:
            db = next(get_db())
        
        try:
            # Process in batches
            for i in range(0, len(search_results), self.batch_size):
                batch = search_results[i:i + self.batch_size]
                batch_content = None
                if cleaned_content:
                    batch_content = cleaned_content[i:i + self.batch_size]
                
                # Store batch
                batch_result = self._store_batch(
                    db,
                    prompt_run_id,
                    batch,
                    batch_content
                )
                
                stored_count += batch_result["stored"]
                duplicate_count += batch_result["duplicates"]
                error_count += batch_result["errors"]
                errors.extend(batch_result["error_messages"])
            
            # Commit all changes
            db.commit()
            
            # Update statistics
            self.stats["total_stored"] += stored_count
            self.stats["duplicates_skipped"] += duplicate_count
            self.stats["errors"] += error_count
            
            # Cache results if enabled
            if self.cache and stored_count > 0:
                # Get prompt text for cache key
                prompt_run = db.query(PromptRun).filter_by(id=prompt_run_id).first()
                if prompt_run and prompt_run.prompt:
                    self.cache.set_results(
                        prompt_run.prompt.text,
                        search_results[:10],  # Cache top 10
                        provider="all"
                    )
            
            logger.info(
                f"Stored {stored_count} results, "
                f"{duplicate_count} duplicates, "
                f"{error_count} errors"
            )
            
        except Exception as e:
            logger.error(f"Error storing search results: {e}")
            db.rollback()
            errors.append(str(e))
            error_count += 1
        
        finally:
            if not self.db_session:
                db.close()
        
        # Calculate storage time
        storage_time = (datetime.now() - start_time).total_seconds() * 1000
        
        return StorageResult(
            success=error_count == 0,
            stored_count=stored_count,
            duplicate_count=duplicate_count,
            error_count=error_count,
            errors=errors,
            storage_time_ms=storage_time
        )
    
    def _store_batch(
        self,
        db: Session,
        prompt_run_id: str,
        results: List[Dict[str, Any]],
        cleaned_content: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """
        Store a batch of results.
        
        Args:
            db: Database session
            prompt_run_id: Prompt run ID
            results: Batch of results
            cleaned_content: Optional cleaned content
            
        Returns:
            Dictionary with batch statistics
        """
        stored = 0
        duplicates = 0
        errors = 0
        error_messages = []
        
        for idx, result in enumerate(results):
            try:
                # Check for duplicate by content hash
                content_hash = result.get("content_hash")
                if content_hash:
                    existing = db.query(SourceResult).filter_by(
                        content_hash=content_hash
                    ).first()
                    
                    if existing:
                        duplicates += 1
                        logger.debug(f"Duplicate content found: {content_hash}")
                        continue
                
                # Create source result
                source_result = SourceResult(
                    id=str(uuid4()),
                    prompt_run_id=prompt_run_id,
                    url=result.get("url"),
                    title=result.get("title"),
                    snippet=result.get("snippet"),
                    content_text=result.get("content"),
                    content_hash=content_hash,
                    provider=result.get("provider"),
                    rank=result.get("provider_rank"),
                    provider_request_id=result.get("provider_request_id"),
                    fetched_at=result.get("fetched_at", datetime.now()),
                    http_status=result.get("status_code", 200),
                    read_time_secs=result.get("fetch_duration_ms", 0) / 1000 if result.get("fetch_duration_ms") else None,
                )
                
                # Add cleaned content if available
                if cleaned_content and idx < len(cleaned_content):
                    clean = cleaned_content[idx]
                    source_result.cleaned_text = clean.get("clean_text")
                    source_result.metadata = clean.get("metadata", {})
                    source_result.quality_score = clean.get("quality_metrics", {}).get("quality_score")
                    source_result.word_count = clean.get("word_count")
                    source_result.language = clean.get("language")
                
                db.add(source_result)
                stored += 1
                
                # Store embedding if provided
                if result.get("embedding"):
                    embedding = Embedding(
                        id=str(uuid4()),
                        owner_type="source_result",
                        owner_id=source_result.id,
                        vector=result["embedding"]
                    )
                    db.add(embedding)
                
            except IntegrityError as e:
                # Duplicate or constraint violation
                duplicates += 1
                db.rollback()
                logger.debug(f"Integrity error (likely duplicate): {e}")
                
            except Exception as e:
                errors += 1
                error_messages.append(f"Error storing result {idx}: {e}")
                logger.error(f"Error storing result: {e}")
                db.rollback()
        
        return {
            "stored": stored,
            "duplicates": duplicates,
            "errors": errors,
            "error_messages": error_messages
        }
    
    def get_stored_results(
        self,
        prompt_run_id: Optional[str] = None,
        url_pattern: Optional[str] = None,
        provider: Optional[str] = None,
        min_quality_score: Optional[float] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[SourceResult]:
        """
        Retrieve stored results with filters.
        
        Args:
            prompt_run_id: Filter by prompt run
            url_pattern: Filter by URL pattern
            provider: Filter by provider
            min_quality_score: Minimum quality score
            limit: Maximum results to return
            offset: Offset for pagination
            
        Returns:
            List of SourceResult objects
        """
        # Get or create session
        if self.db_session:
            db = self.db_session
        else:
            db = next(get_db())
        
        try:
            query = db.query(SourceResult)
            
            # Apply filters
            if prompt_run_id:
                query = query.filter(SourceResult.prompt_run_id == prompt_run_id)
            
            if url_pattern:
                query = query.filter(SourceResult.url.like(f"%{url_pattern}%"))
            
            if provider:
                query = query.filter(SourceResult.provider == provider)
            
            if min_quality_score is not None:
                query = query.filter(SourceResult.quality_score >= min_quality_score)
            
            # Order by rank and fetch time
            query = query.order_by(
                SourceResult.rank.asc(),
                SourceResult.fetched_at.desc()
            )
            
            # Apply pagination
            results = query.offset(offset).limit(limit).all()
            
            return results
            
        finally:
            if not self.db_session:
                db.close()
    
    def get_duplicate_count(self, content_hashes: List[str]) -> int:
        """
        Check how many content hashes already exist.
        
        Args:
            content_hashes: List of content hashes to check
            
        Returns:
            Number of duplicates found
        """
        if not content_hashes:
            return 0
        
        # Get or create session
        if self.db_session:
            db = self.db_session
        else:
            db = next(get_db())
        
        try:
            count = db.query(func.count(SourceResult.id)).filter(
                SourceResult.content_hash.in_(content_hashes)
            ).scalar()
            
            return count or 0
            
        finally:
            if not self.db_session:
                db.close()
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Get storage statistics.
        
        Returns:
            Dictionary of statistics
        """
        # Get or create session
        if self.db_session:
            db = self.db_session
        else:
            db = next(get_db())
        
        try:
            # Get database statistics
            total_results = db.query(func.count(SourceResult.id)).scalar()
            unique_urls = db.query(func.count(func.distinct(SourceResult.url))).scalar()
            avg_quality = db.query(func.avg(SourceResult.quality_score)).scalar()
            
            stats = {
                **self.stats,
                "total_stored_db": total_results or 0,
                "unique_urls": unique_urls or 0,
                "avg_quality_score": float(avg_quality) if avg_quality else 0,
            }
            
            # Add cache stats if available
            if self.cache:
                cache_stats = self.cache.get_cache_stats()
                stats["cache"] = cache_stats
            
            return stats
            
        finally:
            if not self.db_session:
                db.close()