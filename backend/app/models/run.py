"""Run model for tracking workflow executions."""

from typing import TYPE_CHECKING, List, Optional
from uuid import uuid4

from sqlalchemy import JSON, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin

if TYPE_CHECKING:
    from .insight import Insight
    from .prompt import PromptRun
    from .source import SourceResult


class Run(Base, TimestampMixin):
    """Model for tracking individual workflow executions."""

    __tablename__ = "runs"

    id: Mapped[str] = mapped_column(
        UUID(as_uuid=False),
        primary_key=True,
        default=lambda: str(uuid4()),
    )
    workflow_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    workflow_version: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="pending",
        index=True,
    )
    input_parameters: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    output_data: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    extra_metadata: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    total_tokens: Mapped[Optional[int]] = mapped_column()
    total_cost: Mapped[Optional[float]] = mapped_column()
    
    # Relationships
    prompt_runs: Mapped[List["PromptRun"]] = relationship(
        "PromptRun",
        back_populates="run",
        cascade="all, delete-orphan",
        order_by="PromptRun.sequence_number",
    )
    source_results: Mapped[List["SourceResult"]] = relationship(
        "SourceResult",
        back_populates="run",
        cascade="all, delete-orphan",
    )
    insights: Mapped[List["Insight"]] = relationship(
        "Insight",
        back_populates="run",
        cascade="all, delete-orphan",
    )