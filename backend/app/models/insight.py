"""Insight and related models for tracking extracted insights."""

from typing import TYPE_CHECKING, List, Optional
from uuid import uuid4

from sqlalchemy import Float, ForeignKey, JSON, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin

if TYPE_CHECKING:
    from .entity import Entity
    from .run import Run


class Insight(Base, TimestampMixin):
    """Model for tracking insights extracted from source data."""

    __tablename__ = "insights"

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
    insight_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )  # SHA-256 hash for deduplication
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False)
    importance_score: Mapped[Optional[float]] = mapped_column(Float)
    tags: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    extra_metadata: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    
    # Relationships
    run: Mapped["Run"] = relationship("Run", back_populates="insights")
    evidence: Mapped[List["InsightEvidence"]] = relationship(
        "InsightEvidence",
        back_populates="insight",
        cascade="all, delete-orphan",
    )
    insight_entities: Mapped[List["InsightEntity"]] = relationship(
        "InsightEntity",
        back_populates="insight",
        cascade="all, delete-orphan",
    )


class InsightEvidence(Base, TimestampMixin):
    """Model for tracking evidence supporting insights."""

    __tablename__ = "insight_evidence"

    id: Mapped[str] = mapped_column(
        UUID(as_uuid=False),
        primary_key=True,
        default=lambda: str(uuid4()),
    )
    insight_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False),
        ForeignKey("insights.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_type: Mapped[str] = mapped_column(String(100), nullable=False)
    source_reference: Mapped[str] = mapped_column(String(500), nullable=False)
    excerpt: Mapped[str] = mapped_column(Text, nullable=False)
    relevance_score: Mapped[float] = mapped_column(Float, nullable=False)
    extra_metadata: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    
    # Relationships
    insight: Mapped["Insight"] = relationship("Insight", back_populates="evidence")


class InsightEntity(Base, TimestampMixin):
    """Model for linking insights to entities."""

    __tablename__ = "insight_entities"

    id: Mapped[str] = mapped_column(
        UUID(as_uuid=False),
        primary_key=True,
        default=lambda: str(uuid4()),
    )
    insight_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False),
        ForeignKey("insights.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    entity_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False),
        ForeignKey("entities.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    relationship_type: Mapped[str] = mapped_column(String(100), nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False)
    extra_metadata: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    
    # Relationships
    insight: Mapped["Insight"] = relationship("Insight", back_populates="insight_entities")
    entity: Mapped["Entity"] = relationship("Entity", back_populates="insight_entities")

    __table_args__ = (
        UniqueConstraint(
            "insight_id",
            "entity_id",
            "relationship_type",
            name="uq_insight_entity_relationship",
        ),
    )