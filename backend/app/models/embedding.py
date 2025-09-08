"""Embedding model with pgvector support."""

from typing import TYPE_CHECKING, Optional
from uuid import uuid4

from pgvector.sqlalchemy import Vector
from sqlalchemy import ForeignKey, Index, JSON, String, Text, UniqueConstraint, Integer
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin

if TYPE_CHECKING:
    from .insight import Insight
    from .source import Source, SourceResult


class Embedding(Base, TimestampMixin):
    """Model for storing vector embeddings for semantic search."""

    __tablename__ = "embeddings"

    id: Mapped[str] = mapped_column(
        UUID(as_uuid=False),
        primary_key=True,
        default=lambda: str(uuid4()),
    )
    
    # For source documents
    source_id: Mapped[Optional[str]] = mapped_column(
        UUID(as_uuid=False),
        ForeignKey("sources.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    
    # Generic content reference (for other types)
    content_type: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        index=True,
    )  # 'source', 'insight', 'entity', etc.
    content_id: Mapped[Optional[str]] = mapped_column(
        UUID(as_uuid=False),
        nullable=True,
        index=True,
    )  # ID of the source content
    
    # Content and embedding
    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )  # The text that was embedded
    embedding: Mapped[list] = mapped_column(
        JSON,  # Store as JSON array for flexibility
        nullable=False,
    )
    chunk_index: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )  # For ordered chunks
    
    # Metadata
    extra_metadata: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    
    # Relationships
    source: Mapped[Optional["Source"]] = relationship(
        "Source",
        back_populates="embeddings"
    )

    __table_args__ = (
        # Index for source-based lookups
        Index("ix_embeddings_source", "source_id", "chunk_index"),
    )