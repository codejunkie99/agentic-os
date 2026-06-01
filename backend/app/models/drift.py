"""Drift detection models — the output of the reasoning engine."""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Column, String, DateTime, Text, ForeignKey, JSON, Float, Index
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID

from app.core.database import Base


class DriftDetection(Base):
    """A detected drift between intent and reality.
    
    This is the core output of the OODA reasoning engine. Each drift
    represents: "We expected X, but observed Y."
    
    Includes full evidence chain and confidence scoring.
    """

    __tablename__ = "drift_detections"
    __table_args__ = (
        Index("idx_drift_workspace_status", "workspace_id", "status"),
        Index("idx_drift_intent", "intent_id"),
        Index("idx_drift_severity", "workspace_id", "severity"),
        {"schema": "public"},
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("public.workspaces.id"), nullable=False)
    intent_id = Column(UUID(as_uuid=True), ForeignKey("public.intents.id"), nullable=True)
    
    # Drift classification
    drift_type = Column(String(50), nullable=False)
    # implementation_mismatch: code doesn't match spec
    # scope_creep: work exceeds defined scope  
    # stale_priority: intent changed but work continues on old track
    # missing_requirements: required items not addressed
    # velocity_drop: progress slower than planned
    
    # Severity
    severity = Column(String(20), default="medium")  # critical, high, medium, low, info
    
    # The drift: what was expected vs. what was observed
    expected_state = Column(Text, nullable=False)  # "Sprint goal requires OAuth2 JWT implementation"
    observed_state = Column(Text, nullable=False)  # "PR #456 implements session-based auth instead"
    drift_description = Column(Text, nullable=False)  # human-readable explanation
    
    # Evidence chain (TAIR framework: Question, Answer, Evidence)
    evidence = Column(JSON, default=list)
    # [
    #   {"type": "supporting", "source": "linear", "url": "...", "excerpt": "..."},
    #   {"type": "contradicting", "source": "github", "url": "...", "excerpt": "..."}
    # ]
    
    # Reasoning trace
    reasoning_trace = Column(Text, nullable=True)  # how did we arrive at this conclusion?
    
    # Confidence
    confidence = Column(Float, nullable=False)  # 0-1
    detection_method = Column(String(50), default="rule_based")  # rule_based, embedding, llm, hybrid
    
    # Status lifecycle
    status = Column(String(50), default="detected")  # detected, acknowledged, dismissed, resolved, false_positive
    
    # Human feedback
    human_feedback = Column(String(20), nullable=True)  # confirmed, dismissed, false_positive
    feedback_reason = Column(Text, nullable=True)
    feedback_at = Column(DateTime(timezone=True), nullable=True)
    feedback_by = Column(String(255), nullable=True)
    
    # Action taken
    action_id = Column(UUID(as_uuid=True), ForeignKey("public.actions.id"), nullable=True)
    
    # Trigger info
    trigger_type = Column(String(50), default="scheduled")  # event_driven, scheduled, on_demand
    trigger_event_id = Column(UUID(as_uuid=True), ForeignKey("raw_events.events.id"), nullable=True)
    
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    resolved_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    workspace = relationship("Workspace", back_populates="drift_detections")
    intent = relationship("Intent", back_populates="drift_detections")
    action = relationship("Action", back_populates="drift_detection")
