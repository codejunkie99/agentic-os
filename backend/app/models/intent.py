"""Intent / ground-truth layer models."""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Column, String, DateTime, Text, ForeignKey, JSON, Float, Index
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID

from app.core.database import Base


class IntentSource(Base):
    """A document or structured data source that contains intent.
    
    Examples: Linear cycle (sprint), OKR document in Notion, 
    technical spec, architecture decision record.
    """

    __tablename__ = "intent_sources"
    __table_args__ = (
        Index("idx_is_workspace_type", "workspace_id", "source_type"),
        {"schema": "public"},
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("public.workspaces.id"), nullable=False)
    
    source_type = Column(String(50), nullable=False)  # sprint_goal, okr, spec, adr
    source_system = Column(String(50), nullable=False)  # linear, notion, github
    source_id = Column(String(255), nullable=False)  # ID in source system
    
    # Content
    title = Column(String(500), nullable=False)
    raw_text = Column(Text, nullable=True)  # original document text
    parsed_intent = Column(JSON, default=dict)  # structured extracted intent
    
    # Source tracking for diff detection
    source_hash = Column(String(64), nullable=False)  # hash of raw text for change detection
    
    # Hierarchy
    parent_source_id = Column(UUID(as_uuid=True), ForeignKey("public.intent_sources.id"), nullable=True)
    hierarchy_level = Column(String(50), default="team")  # company, product, team, individual
    
    # Validity
    valid_from = Column(DateTime(timezone=True), default=datetime.utcnow)
    valid_to = Column(DateTime(timezone=True), nullable=True)
    
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    workspace = relationship("Workspace", back_populates="intents")
    parent = relationship("IntentSource", remote_side=[id])


class Intent(Base):
    """A parsed, structured intent extracted from an IntentSource.
    
    Represents what SHOULD be happening — the ground truth against which
    we detect drift.
    
    Example: "Implement OAuth2 authentication for mobile apps" with
    requirements: ["JWT tokens", "refresh flow", "logout endpoint"]
    """

    __tablename__ = "intents"
    __table_args__ = (
        Index("idx_intent_workspace", "workspace_id", "status"),
        {"schema": "public"},
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("public.workspaces.id"), nullable=False)
    source_id = Column(UUID(as_uuid=True), ForeignKey("public.intent_sources.id"), nullable=False)
    
    # Intent identity
    intent_type = Column(String(50), nullable=False)  # sprint_goal, okr, spec_requirement, feature
    
    # What should happen
    description = Column(Text, nullable=False)
    requirements = Column(JSON, default=list)  # structured requirements
    success_criteria = Column(JSON, default=list)  # how do we know it's done?
    
    # Ownership and scope
    owner_email = Column(String(255), nullable=True)
    team = Column(String(255), nullable=True)
    deadline = Column(DateTime(timezone=True), nullable=True)
    
    # Status
    status = Column(String(50), default="active")  # active, completed, cancelled, stale
    priority = Column(String(20), default="medium")  # critical, high, medium, low
    
    # Hierarchy linking
    parent_intent_id = Column(UUID(as_uuid=True), ForeignKey("public.intents.id"), nullable=True)
    
    # Verification: linked entities that fulfill this intent
    linked_entity_ids = Column(JSON, default=list)  # list of Entity UUIDs
    
    # Extraction quality
    extraction_confidence = Column(Float, default=0.8)  # 0-1
    extraction_method = Column(String(50), default="llm")  # api, llm, regex, manual
    
    # Validity
    valid_from = Column(DateTime(timezone=True), default=datetime.utcnow)
    valid_to = Column(DateTime(timezone=True), nullable=True)
    
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    workspace = relationship("Workspace", back_populates="intents")
    drift_detections = relationship("DriftDetection", back_populates="intent")
