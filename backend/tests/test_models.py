"""Tests for database models."""

import hashlib
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.models import (
    Base,
    Entity,
    Insight,
    InsightEntity,
    InsightEvidence,
    Prompt,
    PromptRun,
    Run,
    SourceResult,
)


@pytest.fixture
def db_engine():
    """Create a test database engine."""
    # Use SQLite for testing
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    return engine


@pytest.fixture
def db_session(db_engine):
    """Create a test database session."""
    with Session(db_engine) as session:
        yield session


def test_prompt_creation(db_session):
    """Test creating a prompt."""
    prompt = Prompt(
        id=str(uuid4()),
        name="test_prompt",
        template="Test template with {variable}",
        variables={"variable": "string"},
        config={"model": "gpt-4"},
        version=1,
    )
    db_session.add(prompt)
    db_session.commit()
    
    # Query the prompt
    saved_prompt = db_session.query(Prompt).filter_by(name="test_prompt").first()
    assert saved_prompt is not None
    assert saved_prompt.name == "test_prompt"
    assert saved_prompt.version == 1
    assert saved_prompt.is_active is True


def test_run_with_prompt_runs(db_session):
    """Test creating a run with associated prompt runs."""
    # Create a prompt
    prompt = Prompt(
        id=str(uuid4()),
        name="test_prompt",
        template="Test template",
        variables={},
        config={},
    )
    db_session.add(prompt)
    
    # Create a run
    run = Run(
        id=str(uuid4()),
        workflow_name="test_workflow",
        workflow_version="1.0.0",
        status="running",
        input_parameters={"test": "value"},
    )
    db_session.add(run)
    
    # Create prompt runs
    for i in range(3):
        prompt_run = PromptRun(
            id=str(uuid4()),
            run_id=run.id,
            prompt_id=prompt.id,
            sequence_number=i + 1,
            status="completed",
            input_data={"input": f"test_{i}"},
            output_data={"output": f"result_{i}"},
        )
        db_session.add(prompt_run)
    
    db_session.commit()
    
    # Query and verify
    saved_run = db_session.query(Run).filter_by(workflow_name="test_workflow").first()
    assert saved_run is not None
    assert len(saved_run.prompt_runs) == 3
    assert saved_run.prompt_runs[0].sequence_number == 1


def test_entity_unique_constraint(db_session):
    """Test entity unique constraint on type and normalized name."""
    entity1 = Entity(
        id=str(uuid4()),
        entity_type="person",
        name="John Smith",
        normalized_name="john smith",
    )
    db_session.add(entity1)
    db_session.commit()
    
    # Try to add another entity with same type and normalized name
    entity2 = Entity(
        id=str(uuid4()),
        entity_type="person",
        name="JOHN SMITH",
        normalized_name="john smith",
    )
    db_session.add(entity2)
    
    with pytest.raises(Exception):  # Should raise integrity error
        db_session.commit()


def test_insight_with_evidence_and_entities(db_session):
    """Test creating insights with evidence and entity relationships."""
    # Create a run
    run = Run(
        id=str(uuid4()),
        workflow_name="test_workflow",
        workflow_version="1.0.0",
        status="completed",
    )
    db_session.add(run)
    
    # Create an entity
    entity = Entity(
        id=str(uuid4()),
        entity_type="organization",
        name="TestCorp",
        normalized_name="testcorp",
    )
    db_session.add(entity)
    
    # Create an insight
    content = "TestCorp is expanding operations"
    insight = Insight(
        id=str(uuid4()),
        run_id=run.id,
        insight_type="strategic",
        title="TestCorp Expansion",
        content=content,
        content_hash=hashlib.sha256(content.encode()).hexdigest(),
        confidence_score=0.85,
        tags=["expansion", "growth"],
    )
    db_session.add(insight)
    
    # Add evidence
    evidence = InsightEvidence(
        id=str(uuid4()),
        insight_id=insight.id,
        source_type="article",
        source_reference="test-article-1",
        excerpt="expanding operations in Q2",
        relevance_score=0.9,
    )
    db_session.add(evidence)
    
    # Link entity to insight
    insight_entity = InsightEntity(
        id=str(uuid4()),
        insight_id=insight.id,
        entity_id=entity.id,
        relationship_type="subject",
        confidence_score=0.95,
    )
    db_session.add(insight_entity)
    
    db_session.commit()
    
    # Query and verify relationships
    saved_insight = db_session.query(Insight).filter_by(title="TestCorp Expansion").first()
    assert saved_insight is not None
    assert len(saved_insight.evidence) == 1
    assert len(saved_insight.insight_entities) == 1
    assert saved_insight.insight_entities[0].entity.name == "TestCorp"


def test_source_result_deduplication(db_session):
    """Test source result content hash for deduplication."""
    run = Run(
        id=str(uuid4()),
        workflow_name="test_workflow",
        workflow_version="1.0.0",
    )
    db_session.add(run)
    
    content = "This is test content"
    content_hash = hashlib.sha256(content.encode()).hexdigest()
    
    source1 = SourceResult(
        id=str(uuid4()),
        run_id=run.id,
        source_type="web",
        source_name="Test Source",
        content=content,
        content_hash=content_hash,
    )
    db_session.add(source1)
    db_session.commit()
    
    # Query by content hash
    duplicates = db_session.query(SourceResult).filter_by(content_hash=content_hash).all()
    assert len(duplicates) == 1
    assert duplicates[0].content == content