"""Action / agent layer models."""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Column, String, DateTime, Text, ForeignKey, JSON, Float, Index
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID

from app.core.database import Base


class Action(Base):
    """An action taken (or proposed) by the agent.
    
    All actions are logged for provenance and audit. Write actions
    require human approval in v1.
    
    Action types:
    - alert: Slack notification about drift
    - draft_spec: proposed spec update
    - draft_ticket: proposed Linear ticket
    - draft_comment: proposed PR/Slack comment
    - nudge: Slack DM to owner
    """

    __tablename__ = "actions"
    __table_args__ = (
        Index("idx_action_workspace_status", "workspace_id", "status"),
        Index("idx_action_drift", "drift_detection_id"),
        {"schema": "public"},
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("public.workspaces.id"), nullable=False)
    drift_detection_id = Column(UUID(as_uuid=True), ForeignKey("public.drift_detections.id"), nullable=True)
    
    # Action classification
    action_type = Column(String(50), nullable=False)
    # alert_slack: post drift alert to Slack channel
    # draft_spec: propose spec update
    # draft_ticket: propose Linear ticket creation
    # draft_comment: propose comment on PR/issue
    # slack_nudge: DM owner about issue
    
    # Action level
    action_level = Column(String(20), default="read")  # read, draft, write
    approval_required = Column(String(20), default="one_by_one")  # autopilot, batch, one_by_one, human_only
    
    # Content
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)  # human-readable explanation
    draft_content = Column(Text, nullable=True)  # the proposed content (spec, ticket body, etc.)
    
    # Slack delivery
    slack_channel = Column(String(255), nullable=True)
    slack_thread_ts = Column(String(100), nullable=True)  # thread timestamp for conversation
    slack_message_ts = Column(String(100), nullable=True)  # message timestamp for the alert
    
    # Status lifecycle
    status = Column(String(50), default="draft")  # draft, pending_approval, approved, rejected, sent, error
    
    # Human approval
    approved_by = Column(String(255), nullable=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    approval_notes = Column(Text, nullable=True)
    
    # Provenance
    trigger_event_id = Column(UUID(as_uuid=True), ForeignKey("raw_events.events.id"), nullable=True)
    reasoning_summary = Column(Text, nullable=True)  # why was this action proposed?
    model_used = Column(String(100), nullable=True)  # which LLM generated this?
    
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    executed_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    workspace = relationship("Workspace", back_populates="actions")
    drift_detection = relationship("DriftDetection", back_populates="action")
