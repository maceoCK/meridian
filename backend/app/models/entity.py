"""Entity model for tracking people, organizations, and other entities."""

from typing import TYPE_CHECKING, List, Optional
from uuid import uuid4

from sqlalchemy import JSON, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin

if TYPE_CHECKING:
    from .insight import InsightEntity


class Entity(Base, TimestampMixin):
    """Model for tracking entities (people, organizations, etc.)."""

    __tablename__ = "entities"

    id: Mapped[str] = mapped_column(
        UUID(as_uuid=False),
        primary_key=True,
        default=lambda: str(uuid4()),
    )
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    normalized_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,
    )  # Lowercase, stripped version for matching
    description: Mapped[Optional[str]] = mapped_column(Text)
    properties: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    aliases: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    external_ids: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
    )  # Map of system -> ID
    
    # Relationships
    insight_entities: Mapped[List["InsightEntity"]] = relationship(
        "InsightEntity",
        back_populates="entity",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        UniqueConstraint(
            "entity_type",
            "normalized_name",
            name="uq_entity_type_normalized_name",
        ),
    )