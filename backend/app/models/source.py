"""Source models for tracking uploaded documents and data sources used in runs."""

from typing import TYPE_CHECKING, Optional, List
from uuid import uuid4
from datetime import datetime

from sqlalchemy import ForeignKey, JSON, String, Text, Integer, DateTime
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin

if TYPE_CHECKING:
    from .run import Run
    from .embedding import Embedding


class Source(Base, TimestampMixin):
    """Model for uploaded source documents."""
    
    __tablename__ = "sources"
    
    id: Mapped[str] = mapped_column(
        UUID(as_uuid=False),
        primary_key=True,
        default=lambda: str(uuid4()),
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    source_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    file_path: Mapped[Optional[str]] = mapped_column(String(500))
    file_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[Optional[str]] = mapped_column(Text)
    extra_metadata: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    
    # Relationships
    embeddings: Mapped[List["Embedding"]] = relationship(
        "Embedding",
        back_populates="source",
        cascade="all, delete-orphan"
    )


class SourceResult(Base, TimestampMixin):
    """Model for tracking data sources and results from external systems."""

    __tablename__ = "source_results"

    id: Mapped[str] = mapped_column(
        UUID(as_uuid=False),
        primary_key=True,
        default=lambda: str(uuid4()),
    )
    run_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False),
        ForeignKey("runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    source_name: Mapped[str] = mapped_column(String(255), nullable=False)
    query: Mapped[Optional[str]] = mapped_column(Text)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )  # SHA-256 hash for deduplication
    extra_metadata: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    relevance_score: Mapped[Optional[float]] = mapped_column()
    
    # Relationships
    run: Mapped["Run"] = relationship("Run", back_populates="source_results")