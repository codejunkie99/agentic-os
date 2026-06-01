"""Event sourcing model for raw ingested events."""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Column, String, DateTime, Text, ForeignKey, JSON, Index
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID

from app.core.database import Base


class Event(Base):
    """Immutable event log — the source of truth for the entire system.
    
    All events from all connectors are normalized into this canonical schema.
    """

    __tablename__ = "events"
    __table_args__ = (
        Index("idx_events_workspace_source", "workspace_id", "source_system"),
        Index("idx_events_actor", "workspace_id", "actor_id"),
        Index("idx_events_object", "workspace_id", "object_type", "object_id"),
        Index("idx_events_timestamp", "workspace_id", "event_timestamp"),
        {"schema": "raw_events"},
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("public.workspaces.id"), nullable=False)
    
    # Canonical event fields (Actor-Action-Object pattern)
    actor_id = Column(String(255), nullable=False)  # who did it (email or system ID)
    actor_type = Column(String(50), default="user")  # user, system, agent
    action = Column(String(100), nullable=False)  # created, updated, merged, commented
    object_type = Column(String(100), nullable=False)  # ticket, pr, commit, message
    object_id = Column(String(255), nullable=False)  # unique ID in source system
    
    # Source tracking
    source_system = Column(String(50), nullable=False)  # linear, github, slack
    source_event_id = Column(String(255), nullable=False)  # original event ID
    
    # Content and metadata
    title = Column(Text, nullable=True)  # e.g., PR title, ticket title
    body = Column(Text, nullable=True)  # e.g., PR description, message content
    url = Column(Text, nullable=True)  # deep link to source
    
    # Normalized payload
    event_timestamp = Column(DateTime(timezone=True), nullable=False)
    ingested_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    
    # Raw passthrough (for debugging and edge cases)
    raw_payload = Column(JSON, default=dict)
    
    # Processing state
    processed = Column(Boolean, default=False)  # has this been fed to KG?
    processing_error = Column(Text, nullable=True)

    # Relationships
    workspace = relationship("Workspace")
