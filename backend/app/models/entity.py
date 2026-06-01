"""Knowledge graph entity and relationship models."""

import uuid
from datetime import datetime
from typing import Optional

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Column, String, DateTime, Text, ForeignKey, JSON, Float, Index, UniqueConstraint
)
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID

from app.core.database import Base


class Entity(Base):
    """A node in the knowledge graph — represents a real-world object
    (Person, Ticket, PR, Commit, Sprint, Goal, Spec, etc.).
    
    Uses bi-temporal modeling: valid_from/valid_to tracks when the entity
    existed in reality; created_at/updated_at tracks when we learned about it.
    """

    __tablename__ = "entities"
    __table_args__ = (
        Index("idx_entities_workspace_type", "workspace_id", "entity_type"),
        Index("idx_entities_source", "workspace_id", "source_system", "source_id"),
        UniqueConstraint("workspace_id", "source_system", "source_id", "valid_from", name="uq_entity_version"),
        {"schema": "kg"},
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("public.workspaces.id"), nullable=False)
    
    # Entity identity
    entity_type = Column(String(50), nullable=False)  # person, ticket, pr, commit, sprint_goal, spec, team
    source_system = Column(String(50), nullable=False)  # linear, github, slack, notion, agentic_os
    source_id = Column(String(255), nullable=False)  # ID in the source system
    
    # Human-readable
    name = Column(String(500), nullable=False)  # e.g., "Fix auth redirect loop"
    description = Column(Text, nullable=True)
    url = Column(Text, nullable=True)  # deep link
    
    # Bi-temporal validity
    valid_from = Column(DateTime(timezone=True), default=datetime.utcnow)
    valid_to = Column(DateTime(timezone=True), nullable=True)  # NULL = currently valid
    
    # Attributes (flexible schema per entity type)
    attributes = Column(JSON, default=dict)
    # e.g., for Ticket: {"state": "in_progress", "priority": 2, "estimate": 5}
    # e.g., for PR: {"state": "merged", "additions": 150, "deletions": 30}
    
    # Source tracking for provenance
    source_event_id = Column(UUID(as_uuid=True), ForeignKey("raw_events.events.id"), nullable=True)
    confidence = Column(Float, default=1.0)  # 0-1, how confident are we in this entity?
    
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime(timezone=True), nullable=True)  # soft delete

    # Relationships
    workspace = relationship("Workspace", back_populates="entities")
    outgoing_relationships = relationship(
        "Relationship", foreign_keys="Relationship.source_entity_id",
        back_populates="source_entity", cascade="all, delete-orphan"
    )
    incoming_relationships = relationship(
        "Relationship", foreign_keys="Relationship.target_entity_id",
        back_populates="target_entity", cascade="all, delete-orphan"
    )
    embeddings = relationship("EntityEmbedding", back_populates="entity", cascade="all, delete-orphan")


class Relationship(Base):
    """An edge in the knowledge graph — represents a relationship between entities.
    
    Examples:
    - Ticket "implements" SprintGoal
    - PR "references" Ticket  
    - Commit "is_part_of" PR
    - Person "authored" PR
    - Spec "is_fulfilled_by" Ticket
    """

    __tablename__ = "relationships"
    __table_args__ = (
        Index("idx_rel_workspace_type", "workspace_id", "relation_type"),
        Index("idx_rel_source", "source_entity_id"),
        Index("idx_rel_target", "target_entity_id"),
        {"schema": "kg"},
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("public.workspaces.id"), nullable=False)
    
    # Relationship endpoints
    source_entity_id = Column(UUID(as_uuid=True), ForeignKey("kg.entities.id"), nullable=False)
    target_entity_id = Column(UUID(as_uuid=True), ForeignKey("kg.entities.id"), nullable=False)
    relation_type = Column(String(50), nullable=False)  # implements, references, authored, part_of, fulfills
    
    # Bi-temporal validity (same as entities)
    valid_from = Column(DateTime(timezone=True), default=datetime.utcnow)
    valid_to = Column(DateTime(timezone=True), nullable=True)
    
    # Provenance
    extraction_method = Column(String(50), default="system")  # system, regex, nlp, llm, human
    confidence = Column(Float, default=1.0)
    source_event_id = Column(UUID(as_uuid=True), ForeignKey("raw_events.events.id"), nullable=True)
    
    # Evidence (why do we think this relationship exists?)
    evidence = Column(Text, nullable=True)  # e.g., "PR description contains 'Fixes ENG-123'"
    
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    source_entity = relationship("Entity", foreign_keys=[source_entity_id], back_populates="outgoing_relationships")
    target_entity = relationship("Entity", foreign_keys=[target_entity_id], back_populates="incoming_relationships")


class EntityEmbedding(Base):
    """Vector embeddings for semantic search over entities.
    
    Each entity can have multiple embeddings (title, description, combined).
    """

    __tablename__ = "entity_embeddings"
    __table_args__ = (
        Index("idx_emb_workspace", "workspace_id"),
        {"schema": "kg"},
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("public.workspaces.id"), nullable=False)
    entity_id = Column(UUID(as_uuid=True), ForeignKey("kg.entities.id"), nullable=False)
    
    embedding_type = Column(String(50), default="combined")  # title, description, combined
    embedding = Column(Vector(1536), nullable=False)  # OpenAI text-embedding-3-small dimension
    
    # Content hash for stale detection
    content_hash = Column(String(64), nullable=False)
    
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)

    # Relationships
    entity = relationship("Entity", back_populates="embeddings")
