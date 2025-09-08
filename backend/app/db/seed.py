"""Seed data script for development and testing."""

import hashlib
import json
from datetime import datetime
from uuid import uuid4

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.base import init_db
from app.models import (
    Entity,
    Insight,
    InsightEntity,
    InsightEvidence,
    Prompt,
    PromptRun,
    Run,
    SourceResult,
)


def get_content_hash(content: str) -> str:
    """Generate SHA-256 hash of content."""
    return hashlib.sha256(content.encode()).hexdigest()


def create_seed_data(db: Session) -> None:
    """Create seed data for development and testing."""
    
    # Create sample prompts
    prompts = [
        {
            "id": str(uuid4()),
            "name": "entity_extraction",
            "description": "Extract entities from text",
            "template": "Extract all people, organizations, and locations from the following text:\n\n{text}\n\nFormat as JSON.",
            "variables": {"text": "string"},
            "config": {
                "model": "gpt-4",
                "temperature": 0.1,
                "max_tokens": 1000,
            },
            "is_active": True,
            "version": 1,
        },
        {
            "id": str(uuid4()),
            "name": "insight_generation",
            "description": "Generate insights from source data",
            "template": "Analyze the following information and generate key insights:\n\n{context}\n\nFocus on: {focus_areas}",
            "variables": {"context": "string", "focus_areas": "list"},
            "config": {
                "model": "gpt-4",
                "temperature": 0.7,
                "max_tokens": 2000,
            },
            "is_active": True,
            "version": 1,
        },
        {
            "id": str(uuid4()),
            "name": "summarization",
            "description": "Summarize long text",
            "template": "Provide a concise summary of the following text:\n\n{text}\n\nMaximum length: {max_length} words",
            "variables": {"text": "string", "max_length": "integer"},
            "config": {
                "model": "gpt-3.5-turbo",
                "temperature": 0.3,
                "max_tokens": 500,
            },
            "is_active": True,
            "version": 1,
        },
    ]
    
    for prompt_data in prompts:
        prompt = Prompt(**prompt_data)
        db.add(prompt)
    
    # Create sample run
    run = Run(
        id=str(uuid4()),
        workflow_name="market_analysis",
        workflow_version="1.0.0",
        status="completed",
        input_parameters={
            "target_company": "TechCorp",
            "analysis_depth": "comprehensive",
            "date_range": "2024-01-01 to 2024-12-31",
        },
        output_data={
            "insights_count": 5,
            "entities_found": 12,
            "confidence_avg": 0.85,
        },
        metadata={
            "user_id": "user_123",
            "department": "Research",
            "tags": ["quarterly_review", "tech_sector"],
        },
        total_tokens=15000,
        total_cost=0.45,
    )
    db.add(run)
    
    # Create sample prompt runs
    prompt_runs = [
        {
            "id": str(uuid4()),
            "run_id": run.id,
            "prompt_id": prompts[0]["id"],
            "sequence_number": 1,
            "input_data": {
                "text": "TechCorp announced a partnership with GlobalSoft led by CEO John Smith."
            },
            "output_data": {
                "entities": [
                    {"type": "organization", "name": "TechCorp"},
                    {"type": "organization", "name": "GlobalSoft"},
                    {"type": "person", "name": "John Smith", "role": "CEO"},
                ]
            },
            "model_config": prompts[0]["config"],
            "tokens_used": 250,
            "latency_ms": 1200,
            "status": "completed",
        },
        {
            "id": str(uuid4()),
            "run_id": run.id,
            "prompt_id": prompts[1]["id"],
            "sequence_number": 2,
            "input_data": {
                "context": "TechCorp and GlobalSoft partnership analysis...",
                "focus_areas": ["market_impact", "competitive_advantage"],
            },
            "output_data": {
                "insights": [
                    {
                        "type": "strategic",
                        "content": "Partnership strengthens market position",
                        "confidence": 0.9,
                    }
                ]
            },
            "model_config": prompts[1]["config"],
            "tokens_used": 800,
            "latency_ms": 2500,
            "status": "completed",
        },
    ]
    
    for pr_data in prompt_runs:
        prompt_run = PromptRun(**pr_data)
        db.add(prompt_run)
    
    # Create sample source results
    source_content = "TechCorp, a leading technology company, announced a strategic partnership with GlobalSoft today."
    source_result = SourceResult(
        id=str(uuid4()),
        run_id=run.id,
        source_type="news_article",
        source_name="Tech Daily News",
        query="TechCorp partnership announcement",
        content=source_content,
        content_hash=get_content_hash(source_content),
        metadata={
            "url": "https://techdaily.com/techcorp-partnership",
            "published_date": "2024-03-15",
            "author": "Jane Doe",
        },
        relevance_score=0.95,
    )
    db.add(source_result)
    
    # Create sample entities
    entities = [
        {
            "id": str(uuid4()),
            "entity_type": "organization",
            "name": "TechCorp",
            "normalized_name": "techcorp",
            "description": "Leading technology company specializing in AI and cloud solutions",
            "properties": {
                "industry": "Technology",
                "founded": "2010",
                "headquarters": "San Francisco, CA",
            },
            "aliases": ["TechCorp Inc.", "Tech Corporation"],
            "external_ids": {"ticker": "TECH", "linkedin": "techcorp"},
        },
        {
            "id": str(uuid4()),
            "entity_type": "organization",
            "name": "GlobalSoft",
            "normalized_name": "globalsoft",
            "description": "International software development company",
            "properties": {
                "industry": "Software",
                "founded": "2005",
                "headquarters": "New York, NY",
            },
            "aliases": ["GlobalSoft LLC"],
            "external_ids": {"ticker": "GLBL"},
        },
        {
            "id": str(uuid4()),
            "entity_type": "person",
            "name": "John Smith",
            "normalized_name": "john smith",
            "description": "CEO of GlobalSoft",
            "properties": {
                "title": "Chief Executive Officer",
                "company": "GlobalSoft",
            },
            "aliases": ["J. Smith"],
            "external_ids": {"linkedin": "john-smith-ceo"},
        },
    ]
    
    for entity_data in entities:
        entity = Entity(**entity_data)
        db.add(entity)
    
    # Create sample insights
    insight_content = "The strategic partnership between TechCorp and GlobalSoft represents a significant market consolidation."
    insight = Insight(
        id=str(uuid4()),
        run_id=run.id,
        insight_type="strategic_analysis",
        title="TechCorp-GlobalSoft Partnership Impact",
        content=insight_content,
        content_hash=get_content_hash(insight_content),
        confidence_score=0.85,
        importance_score=0.9,
        tags=["partnership", "market_analysis", "tech_sector"],
        metadata={
            "source_count": 3,
            "analysis_method": "comparative",
        },
    )
    db.add(insight)
    
    # Create insight evidence
    evidence = InsightEvidence(
        id=str(uuid4()),
        insight_id=insight.id,
        source_type="news_article",
        source_reference="Tech Daily News - March 15, 2024",
        excerpt="announced a strategic partnership with GlobalSoft today",
        relevance_score=0.95,
        metadata={"paragraph": 1, "sentence": 1},
    )
    db.add(evidence)
    
    # Link insights to entities
    for i, entity in enumerate(entities[:2]):  # Link first two entities
        insight_entity = InsightEntity(
            id=str(uuid4()),
            insight_id=insight.id,
            entity_id=entity["id"],
            relationship_type="mentioned_in",
            confidence_score=0.9,
            metadata={"position": i},
        )
        db.add(insight_entity)
    
    # Commit all changes
    db.commit()
    print("Seed data created successfully!")


def main():
    """Main function to run seed script."""
    import os
    
    # Get database URL
    database_url = os.getenv(
        "DATABASE_URL",
        "postgresql://meridian:meridian@localhost:5432/meridian",
    )
    
    # Create engine and initialize database
    engine = create_engine(database_url)
    init_db()
    
    # Create session and seed data
    with Session(engine) as db:
        # Check if data already exists
        existing_prompts = db.query(Prompt).count()
        if existing_prompts > 0:
            print("Database already contains data. Skipping seed.")
            return
        
        create_seed_data(db)


if __name__ == "__main__":
    main()