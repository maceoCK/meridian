"""Source document management service."""

import hashlib
import json
import logging
import mimetypes
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional, BinaryIO
from uuid import uuid4
import aiofiles
from fastapi import UploadFile, HTTPException, status

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete
from sqlalchemy.orm import selectinload

from app.models.source import Source
from app.models.embedding import Embedding
from app.services.embedding import EmbeddingService
from app.services.cleaner.extractors import TextExtractor, MarkdownExtractor, PDFExtractor
from app.core.config import settings

logger = logging.getLogger(__name__)


class SourceManager:
    """Manages source document upload, processing, and storage."""
    
    def __init__(
        self,
        db: AsyncSession,
        embedding_service: Optional[EmbeddingService] = None,
        storage_path: Optional[Path] = None
    ):
        """
        Initialize source manager.
        
        Args:
            db: Database session
            embedding_service: Service for generating embeddings
            storage_path: Path for storing uploaded files
        """
        self.db = db
        self.embedding_service = embedding_service or EmbeddingService()
        self.storage_path = storage_path or Path("/tmp/meridian/sources")
        self.storage_path.mkdir(parents=True, exist_ok=True)
        
        # Initialize extractors
        self.extractors = {
            ".txt": TextExtractor(),
            ".md": MarkdownExtractor(),
            ".pdf": PDFExtractor(),
            ".json": TextExtractor(),
            ".csv": TextExtractor(),
        }
    
    async def upload_source(
        self,
        file: UploadFile,
        name: Optional[str] = None,
        description: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Source:
        """
        Upload and process a source document.
        
        Args:
            file: Uploaded file
            name: Optional source name
            description: Optional description
            metadata: Optional metadata
            
        Returns:
            Created source record
            
        Raises:
            HTTPException: If file type not supported or processing fails
        """
        # Validate file type
        file_ext = Path(file.filename).suffix.lower()
        if file_ext not in settings.ALLOWED_FILE_TYPES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File type {file_ext} not supported. Allowed types: {settings.ALLOWED_FILE_TYPES}"
            )
        
        # Check file size
        file_content = await file.read()
        file_size = len(file_content)
        max_size = settings.MAX_FILE_SIZE_MB * 1024 * 1024
        
        if file_size > max_size:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File size {file_size / 1024 / 1024:.2f}MB exceeds maximum {settings.MAX_FILE_SIZE_MB}MB"
            )
        
        # Calculate file hash
        file_hash = hashlib.sha256(file_content).hexdigest()
        
        # Check for duplicate
        existing = await self.db.execute(
            select(Source).where(Source.file_hash == file_hash)
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="File already uploaded (duplicate hash)"
            )
        
        # Save file to storage
        source_id = str(uuid4())
        file_path = self.storage_path / f"{source_id}{file_ext}"
        
        async with aiofiles.open(file_path, 'wb') as f:
            await f.write(file_content)
        
        # Extract text content
        try:
            extractor = self.extractors.get(file_ext, TextExtractor())
            extracted_text = await self._extract_text(file_path, extractor)
        except Exception as e:
            logger.error(f"Failed to extract text from {file.filename}: {e}")
            # Clean up file
            file_path.unlink(missing_ok=True)
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Failed to process file: {str(e)}"
            )
        
        # Create source record
        source = Source(
            id=source_id,
            name=name or file.filename,
            description=description,
            source_type=file_ext[1:],  # Remove dot
            file_path=str(file_path),
            file_hash=file_hash,
            file_size=file_size,
            content=extracted_text,
            extra_metadata=metadata or {},
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        
        self.db.add(source)
        
        # Generate embeddings for chunks
        if self.embedding_service and extracted_text:
            chunks = self._chunk_text(extracted_text)
            embeddings = await self.embedding_service.embed_batch(chunks)
            
            for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
                embed_record = Embedding(
                    id=str(uuid4()),
                    source_id=source_id,
                    content_type='source',
                    content_id=source_id,
                    content=chunk,
                    embedding=embedding if isinstance(embedding, list) else embedding.tolist(),
                    chunk_index=i,
                    extra_metadata={"chunk_size": len(chunk)},
                    created_at=datetime.utcnow()
                )
                self.db.add(embed_record)
        
        await self.db.commit()
        await self.db.refresh(source)
        
        return source
    
    async def list_sources(
        self,
        skip: int = 0,
        limit: int = 100,
        source_type: Optional[str] = None
    ) -> List[Source]:
        """
        List sources with pagination.
        
        Args:
            skip: Number of records to skip
            limit: Maximum number of records to return
            source_type: Optional filter by source type
            
        Returns:
            List of sources
        """
        query = select(Source)
        
        if source_type:
            query = query.where(Source.source_type == source_type)
        
        query = query.order_by(Source.created_at.desc())
        query = query.offset(skip).limit(limit)
        
        result = await self.db.execute(query)
        return result.scalars().all()
    
    async def get_source(self, source_id: str) -> Optional[Source]:
        """
        Get a specific source by ID.
        
        Args:
            source_id: Source ID
            
        Returns:
            Source if found, None otherwise
        """
        result = await self.db.execute(
            select(Source).where(Source.id == source_id)
        )
        return result.scalar_one_or_none()
    
    async def get_source_content(self, source_id: str) -> Optional[Dict[str, Any]]:
        """
        Get source content with chunks.
        
        Args:
            source_id: Source ID
            
        Returns:
            Source content and chunks if found
        """
        source = await self.get_source(source_id)
        if not source:
            return None
        
        # Get embeddings/chunks
        result = await self.db.execute(
            select(Embedding)
            .where(Embedding.source_id == source_id)
            .order_by(Embedding.chunk_index)
        )
        chunks = result.scalars().all()
        
        return {
            "id": source.id,
            "name": source.name,
            "content": source.content,
            "chunks": [
                {
                    "index": chunk.chunk_index,
                    "content": chunk.content,
                    "metadata": chunk.extra_metadata
                }
                for chunk in chunks
            ],
            "total_chunks": len(chunks)
        }
    
    async def delete_source(self, source_id: str) -> bool:
        """
        Delete a source and its associated data.
        
        Args:
            source_id: Source ID
            
        Returns:
            True if deleted, False if not found
        """
        source = await self.get_source(source_id)
        if not source:
            return False
        
        # Delete file from storage
        if source.file_path:
            Path(source.file_path).unlink(missing_ok=True)
        
        # Delete embeddings
        await self.db.execute(
            delete(Embedding).where(Embedding.source_id == source_id)
        )
        
        # Delete source
        await self.db.delete(source)
        await self.db.commit()
        
        return True
    
    async def reprocess_source(self, source_id: str) -> Optional[Source]:
        """
        Reprocess a source document.
        
        Args:
            source_id: Source ID
            
        Returns:
            Updated source if successful
        """
        source = await self.get_source(source_id)
        if not source or not source.file_path:
            return None
        
        file_path = Path(source.file_path)
        if not file_path.exists():
            logger.error(f"Source file not found: {file_path}")
            return None
        
        # Re-extract text
        file_ext = file_path.suffix.lower()
        extractor = self.extractors.get(file_ext, TextExtractor())
        
        try:
            extracted_text = await self._extract_text(file_path, extractor)
        except Exception as e:
            logger.error(f"Failed to reprocess source {source_id}: {e}")
            return None
        
        # Update source content
        source.content = extracted_text
        source.updated_at = datetime.utcnow()
        
        # Delete old embeddings
        self.db.execute(
            delete(Embedding).where(Embedding.source_id == source_id)
        )
        
        # Generate new embeddings
        if self.embedding_service and extracted_text:
            chunks = self._chunk_text(extracted_text)
            embeddings = await self.embedding_service.embed_batch(chunks)
            
            for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
                embed_record = Embedding(
                    id=str(uuid4()),
                    source_id=source_id,
                    content_type='source',
                    content_id=source_id,
                    content=chunk,
                    embedding=embedding if isinstance(embedding, list) else embedding.tolist(),
                    chunk_index=i,
                    extra_metadata={"chunk_size": len(chunk)},
                    created_at=datetime.utcnow()
                )
                self.db.add(embed_record)
        
        await self.db.commit()
        await self.db.refresh(source)
        
        return source
    
    async def _extract_text(self, file_path: Path, extractor) -> str:
        """
        Extract text from file.
        
        Args:
            file_path: Path to file
            extractor: Extractor instance
            
        Returns:
            Extracted text
        """
        # For async compatibility
        if hasattr(extractor, 'extract_async'):
            return await extractor.extract_async(str(file_path))
        else:
            # Run sync extractor
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            return extractor.extract(content)
    
    def _chunk_text(
        self,
        text: str,
        chunk_size: int = 1000,
        chunk_overlap: int = 200
    ) -> List[str]:
        """
        Split text into overlapping chunks.
        
        Args:
            text: Text to chunk
            chunk_size: Maximum chunk size
            chunk_overlap: Overlap between chunks
            
        Returns:
            List of text chunks
        """
        if not text:
            return []
        
        chunks = []
        start = 0
        text_len = len(text)
        
        while start < text_len:
            end = min(start + chunk_size, text_len)
            
            # Try to break at sentence boundary
            if end < text_len:
                # Look for sentence end
                for sep in ['. ', '.\n', '! ', '!\n', '? ', '?\n']:
                    last_sep = text.rfind(sep, start, end)
                    if last_sep != -1:
                        end = last_sep + len(sep)
                        break
            
            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)
            
            start = end - chunk_overlap if end < text_len else text_len
        
        return chunks