"""Database connection and session management."""

import os
from typing import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

# Import all models to ensure they're registered with Base
from app.models import (
    Base,
    Embedding,
    Entity,
    Insight,
    InsightEntity,
    InsightEvidence,
    Prompt,
    PromptRun,
    Run,
    SourceResult,
)

# Database URL from environment variable
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://meridian:meridian@localhost:5432/meridian",
)

# Create engine
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
    echo=os.getenv("SQL_ECHO", "false").lower() == "true",
)

# Create session factory
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


def get_db() -> Generator[Session, None, None]:
    """Get database session for dependency injection."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Initialize database with pgvector extension and create tables."""
    with engine.begin() as conn:
        # Create pgvector extension
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS \"uuid-ossp\""))
        conn.commit()
    
    # Create all tables
    Base.metadata.create_all(bind=engine)


def drop_db() -> None:
    """Drop all tables (for testing/development only)."""
    Base.metadata.drop_all(bind=engine)