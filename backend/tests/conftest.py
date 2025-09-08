"""Pytest configuration and fixtures."""

import asyncio
import os
import sys
from pathlib import Path
from typing import AsyncGenerator, Generator
from uuid import uuid4

import pytest
import pytest_asyncio
from faker import Faker
from fastapi.testclient import TestClient
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool
import redis.asyncio as redis

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.main import app
from app.models.base import Base
from app.api.v1.dependencies import get_db, get_redis
from app.core.config import settings

# Test database URL
TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://meridian:meridian_pass@localhost:5434/meridian_test"
)

# Create async engine for tests
test_engine = create_async_engine(
    TEST_DATABASE_URL,
    poolclass=NullPool,  # Disable pooling for tests
    echo=False
)

# Create sessionmaker
TestSessionLocal = sessionmaker(
    test_engine,
    class_=AsyncSession,
    expire_on_commit=False
)

# Faker instance
fake = Faker()


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="function")
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Create database session for tests."""
    async with test_engine.begin() as conn:
        # Create all tables
        await conn.run_sync(Base.metadata.create_all)
    
    async with TestSessionLocal() as session:
        yield session
        await session.rollback()
    
    async with test_engine.begin() as conn:
        # Drop all tables after test
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture(scope="function")
async def redis_client() -> AsyncGenerator[redis.Redis, None]:
    """Create Redis client for tests."""
    client = redis.from_url(
        settings.REDIS_URL or "redis://localhost:6379/1",  # Use DB 1 for tests
        encoding="utf-8",
        decode_responses=True
    )
    
    # Clear test database
    await client.flushdb()
    
    yield client
    
    # Cleanup
    await client.flushdb()
    await client.close()


@pytest.fixture(scope="function")
def client(db_session: AsyncSession, redis_client: redis.Redis) -> TestClient:
    """Create test client with overridden dependencies."""
    
    async def override_get_db():
        yield db_session
    
    async def override_get_redis():
        yield redis_client
    
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_redis] = override_get_redis
    
    with TestClient(app) as test_client:
        yield test_client
    
    app.dependency_overrides.clear()


@pytest_asyncio.fixture(scope="function")
async def async_client(db_session: AsyncSession, redis_client: redis.Redis) -> AsyncGenerator[AsyncClient, None]:
    """Create async test client."""
    
    async def override_get_db():
        yield db_session
    
    async def override_get_redis():
        yield redis_client
    
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_redis] = override_get_redis
    
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac
    
    app.dependency_overrides.clear()


@pytest.fixture
def api_key() -> str:
    """Get test API key."""
    return "test-api-key-1"


@pytest.fixture
def headers(api_key: str) -> dict:
    """Get headers with API key."""
    return {"X-API-Key": api_key}


@pytest.fixture
def sample_run_data() -> dict:
    """Sample run creation data."""
    return {
        "prompt": fake.text(max_nb_chars=100),
        "search_query": fake.text(max_nb_chars=50),
        "options": {
            "extract_entities": True,
            "cluster_insights": True,
            "merge_similar": True,
            "calculate_confidence": True,
            "max_sources": 5,
            "confidence_threshold": 0.5,
            "similarity_threshold": 0.75
        },
        "metadata": {
            "user": fake.user_name(),
            "project": fake.word()
        }
    }


@pytest.fixture
def sample_insight_data() -> dict:
    """Sample insight data."""
    return {
        "id": str(uuid4()),
        "run_id": str(uuid4()),
        "content": fake.text(max_nb_chars=200),
        "type": "trend",
        "confidence_score": 0.85,
        "importance_score": 7,
        "extra_metadata": {
            "entities": [fake.company(), fake.company()],
            "tags": [fake.word(), fake.word()],
            "source_ids": [str(uuid4()), str(uuid4())]
        }
    }


@pytest.fixture
def mock_search_results():
    """Mock search results."""
    return [
        {
            "url": fake.url(),
            "title": fake.sentence(),
            "snippet": fake.text(max_nb_chars=200),
            "score": 0.95
        }
        for _ in range(3)
    ]


@pytest.fixture
def mock_fetch_results():
    """Mock fetch results."""
    return [
        {
            "url": fake.url(),
            "content": fake.text(max_nb_chars=1000),
            "content_type": "text/html",
            "error": None
        }
        for _ in range(3)
    ]


@pytest.fixture
def mock_analysis_result():
    """Mock analysis pipeline result."""
    return {
        "insights": [
            {
                "content": fake.text(max_nb_chars=200),
                "type": "trend",
                "confidence_score": 0.85,
                "importance_score": 7,
                "entities": [],
                "evidence": []
            }
            for _ in range(5)
        ],
        "summary": fake.text(max_nb_chars=500),
        "total_sources": 3,
        "total_insights_extracted": 10,
        "total_insights_final": 5,
        "processing_time": 15.5,
        "total_cost": 0.025
    }