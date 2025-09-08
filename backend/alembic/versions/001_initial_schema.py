"""Initial schema creation with all base tables.

Revision ID: 001
Revises: 
Create Date: 2025-01-06 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from pgvector.sqlalchemy import Vector

# revision identifiers, used by Alembic.
revision: str = '001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create all tables and extensions."""
    
    # Create extensions
    op.execute('CREATE EXTENSION IF NOT EXISTS vector')
    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')
    
    # Create prompts table
    op.create_table(
        'prompts',
        sa.Column('id', postgresql.UUID(as_uuid=False), primary_key=True, default=sa.text('uuid_generate_v4()')),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('description', sa.Text()),
        sa.Column('template', sa.Text(), nullable=False),
        sa.Column('variables', postgresql.JSON(), nullable=False, server_default='{}'),
        sa.Column('config', postgresql.JSON(), nullable=False, server_default='{}'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.UniqueConstraint('name', 'version', name='uq_prompt_name_version'),
        sa.Index('ix_prompts_name', 'name'),
    )
    
    # Create runs table
    op.create_table(
        'runs',
        sa.Column('id', postgresql.UUID(as_uuid=False), primary_key=True, default=sa.text('uuid_generate_v4()')),
        sa.Column('workflow_name', sa.String(255), nullable=False),
        sa.Column('workflow_version', sa.String(50), nullable=False),
        sa.Column('status', sa.String(50), nullable=False, server_default='pending'),
        sa.Column('input_parameters', postgresql.JSON(), nullable=False, server_default='{}'),
        sa.Column('output_data', postgresql.JSON(), nullable=False, server_default='{}'),
        sa.Column('metadata', postgresql.JSON(), nullable=False, server_default='{}'),
        sa.Column('error_message', sa.Text()),
        sa.Column('total_tokens', sa.Integer()),
        sa.Column('total_cost', sa.Float()),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Index('ix_runs_workflow_name', 'workflow_name'),
        sa.Index('ix_runs_status', 'status'),
    )
    
    # Create prompt_runs table
    op.create_table(
        'prompt_runs',
        sa.Column('id', postgresql.UUID(as_uuid=False), primary_key=True, default=sa.text('uuid_generate_v4()')),
        sa.Column('run_id', postgresql.UUID(as_uuid=False), sa.ForeignKey('runs.id', ondelete='CASCADE'), nullable=False),
        sa.Column('prompt_id', postgresql.UUID(as_uuid=False), sa.ForeignKey('prompts.id', ondelete='CASCADE'), nullable=False),
        sa.Column('sequence_number', sa.Integer(), nullable=False),
        sa.Column('input_data', postgresql.JSON(), nullable=False, server_default='{}'),
        sa.Column('output_data', postgresql.JSON(), nullable=False, server_default='{}'),
        sa.Column('model_config', postgresql.JSON(), nullable=False, server_default='{}'),
        sa.Column('tokens_used', sa.Integer()),
        sa.Column('latency_ms', sa.Integer()),
        sa.Column('status', sa.String(50), nullable=False, server_default='pending'),
        sa.Column('error_message', sa.Text()),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.UniqueConstraint('run_id', 'sequence_number', name='uq_run_sequence'),
        sa.Index('ix_prompt_runs_run_id', 'run_id'),
        sa.Index('ix_prompt_runs_prompt_id', 'prompt_id'),
        sa.Index('ix_prompt_runs_status', 'status'),
    )
    
    # Create source_results table
    op.create_table(
        'source_results',
        sa.Column('id', postgresql.UUID(as_uuid=False), primary_key=True, default=sa.text('uuid_generate_v4()')),
        sa.Column('run_id', postgresql.UUID(as_uuid=False), sa.ForeignKey('runs.id', ondelete='CASCADE'), nullable=False),
        sa.Column('source_type', sa.String(100), nullable=False),
        sa.Column('source_name', sa.String(255), nullable=False),
        sa.Column('query', sa.Text()),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('content_hash', sa.String(64), nullable=False),
        sa.Column('metadata', postgresql.JSON(), nullable=False, server_default='{}'),
        sa.Column('relevance_score', sa.Float()),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Index('ix_source_results_run_id', 'run_id'),
        sa.Index('ix_source_results_source_type', 'source_type'),
        sa.Index('ix_source_results_content_hash', 'content_hash'),
    )
    
    # Create entities table
    op.create_table(
        'entities',
        sa.Column('id', postgresql.UUID(as_uuid=False), primary_key=True, default=sa.text('uuid_generate_v4()')),
        sa.Column('entity_type', sa.String(50), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('normalized_name', sa.String(255), nullable=False),
        sa.Column('description', sa.Text()),
        sa.Column('properties', postgresql.JSON(), nullable=False, server_default='{}'),
        sa.Column('aliases', postgresql.JSON(), nullable=False, server_default='[]'),
        sa.Column('external_ids', postgresql.JSON(), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.UniqueConstraint('entity_type', 'normalized_name', name='uq_entity_type_normalized_name'),
        sa.Index('ix_entities_entity_type', 'entity_type'),
        sa.Index('ix_entities_name', 'name'),
        sa.Index('ix_entities_normalized_name', 'normalized_name'),
    )
    
    # Create insights table
    op.create_table(
        'insights',
        sa.Column('id', postgresql.UUID(as_uuid=False), primary_key=True, default=sa.text('uuid_generate_v4()')),
        sa.Column('run_id', postgresql.UUID(as_uuid=False), sa.ForeignKey('runs.id', ondelete='CASCADE'), nullable=False),
        sa.Column('insight_type', sa.String(100), nullable=False),
        sa.Column('title', sa.String(500), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('content_hash', sa.String(64), nullable=False),
        sa.Column('confidence_score', sa.Float(), nullable=False),
        sa.Column('importance_score', sa.Float()),
        sa.Column('tags', postgresql.JSON(), nullable=False, server_default='[]'),
        sa.Column('metadata', postgresql.JSON(), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Index('ix_insights_run_id', 'run_id'),
        sa.Index('ix_insights_insight_type', 'insight_type'),
        sa.Index('ix_insights_content_hash', 'content_hash'),
    )
    
    # Create insight_evidence table
    op.create_table(
        'insight_evidence',
        sa.Column('id', postgresql.UUID(as_uuid=False), primary_key=True, default=sa.text('uuid_generate_v4()')),
        sa.Column('insight_id', postgresql.UUID(as_uuid=False), sa.ForeignKey('insights.id', ondelete='CASCADE'), nullable=False),
        sa.Column('source_type', sa.String(100), nullable=False),
        sa.Column('source_reference', sa.String(500), nullable=False),
        sa.Column('excerpt', sa.Text(), nullable=False),
        sa.Column('relevance_score', sa.Float(), nullable=False),
        sa.Column('metadata', postgresql.JSON(), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Index('ix_insight_evidence_insight_id', 'insight_id'),
    )
    
    # Create insight_entities table
    op.create_table(
        'insight_entities',
        sa.Column('id', postgresql.UUID(as_uuid=False), primary_key=True, default=sa.text('uuid_generate_v4()')),
        sa.Column('insight_id', postgresql.UUID(as_uuid=False), sa.ForeignKey('insights.id', ondelete='CASCADE'), nullable=False),
        sa.Column('entity_id', postgresql.UUID(as_uuid=False), sa.ForeignKey('entities.id', ondelete='CASCADE'), nullable=False),
        sa.Column('relationship_type', sa.String(100), nullable=False),
        sa.Column('confidence_score', sa.Float(), nullable=False),
        sa.Column('metadata', postgresql.JSON(), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.UniqueConstraint('insight_id', 'entity_id', 'relationship_type', name='uq_insight_entity_relationship'),
        sa.Index('ix_insight_entities_insight_id', 'insight_id'),
        sa.Index('ix_insight_entities_entity_id', 'entity_id'),
    )
    
    # Create embeddings table with pgvector support
    op.create_table(
        'embeddings',
        sa.Column('id', postgresql.UUID(as_uuid=False), primary_key=True, default=sa.text('uuid_generate_v4()')),
        sa.Column('content_type', sa.String(50), nullable=False),
        sa.Column('content_id', postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column('content_text', sa.Text(), nullable=False),
        sa.Column('content_hash', sa.String(64), nullable=False),
        sa.Column('embedding_model', sa.String(100), nullable=False, server_default='text-embedding-ada-002'),
        sa.Column('embedding', Vector(1536), nullable=False),
        sa.Column('metadata', postgresql.JSON(), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.UniqueConstraint('content_type', 'content_id', 'embedding_model', name='uq_embedding_content'),
        sa.Index('ix_embeddings_content_type', 'content_type'),
        sa.Index('ix_embeddings_content_id', 'content_id'),
        sa.Index('ix_embeddings_content_hash', 'content_hash'),
    )
    
    # Create IVFFlat index for vector similarity search
    op.execute("""
        CREATE INDEX ix_embeddings_vector 
        ON embeddings 
        USING ivfflat (embedding vector_cosine_ops) 
        WITH (lists = 100)
    """)


def downgrade() -> None:
    """Drop all tables."""
    op.drop_table('embeddings')
    op.drop_table('insight_entities')
    op.drop_table('insight_evidence')
    op.drop_table('insights')
    op.drop_table('entities')
    op.drop_table('source_results')
    op.drop_table('prompt_runs')
    op.drop_table('runs')
    op.drop_table('prompts')