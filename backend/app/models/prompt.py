"""Prompt and PromptRun models."""

from typing import TYPE_CHECKING, List, Optional
from uuid import uuid4

from sqlalchemy import JSON, Boolean, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin

if TYPE_CHECKING:
    from .run import Run


class Prompt(Base, TimestampMixin):
    """Model for storing prompt templates."""

    __tablename__ = "prompts"

    id: Mapped[str] = mapped_column(
        UUID(as_uuid=False),
        primary_key=True,
        default=lambda: str(uuid4()),
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text)
    template: Mapped[str] = mapped_column(Text, nullable=False)
    variables: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    config: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    version: Mapped[int] = mapped_column(default=1, nullable=False)
    
    # Relationships
    prompt_runs: Mapped[List["PromptRun"]] = relationship(
        "PromptRun",
        back_populates="prompt",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        UniqueConstraint("name", "version", name="uq_prompt_name_version"),
    )


class PromptRun(Base, TimestampMixin):
    """Model for storing individual executions of prompts within a run."""

    __tablename__ = "prompt_runs"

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
    prompt_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False),
        ForeignKey("prompts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sequence_number: Mapped[int] = mapped_column(nullable=False)
    input_data: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    output_data: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    model_config: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    tokens_used: Mapped[Optional[int]] = mapped_column()
    latency_ms: Mapped[Optional[int]] = mapped_column()
    status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="pending",
        index=True,
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    
    # Relationships
    run: Mapped["Run"] = relationship("Run", back_populates="prompt_runs")
    prompt: Mapped["Prompt"] = relationship("Prompt", back_populates="prompt_runs")

    __table_args__ = (
        UniqueConstraint("run_id", "sequence_number", name="uq_run_sequence"),
    )