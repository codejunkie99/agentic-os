"""Workspace and connector configuration models."""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Column, String, DateTime, Text, ForeignKey, JSON, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID

from app.core.database import Base


class Workspace(Base):
    """A workspace represents a single customer/tenant."""

    __tablename__ = "workspaces"
    __table_args__ = {"schema": "public"}

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    slug = Column(String(100), unique=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)
    status = Column(String(20), default="active")  # active, paused, archived
    settings = Column(JSON, default=dict)

    # Relationships
    connectors = relationship("ConnectorConfig", back_populates="workspace", cascade="all, delete-orphan")
    entities = relationship("Entity", back_populates="workspace", cascade="all, delete-orphan")
    intents = relationship("Intent", back_populates="workspace", cascade="all, delete-orphan")
    drift_detections = relationship("DriftDetection", back_populates="workspace", cascade="all, delete-orphan")
    actions = relationship("Action", back_populates="workspace", cascade="all, delete-orphan")


class ConnectorConfig(Base):
    """Configuration for a source system connector."""

    __tablename__ = "connector_configs"
    __table_args__ = {"schema": "public"}

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("public.workspaces.id"), nullable=False)
    connector_type = Column(String(50), nullable=False)  # linear, github, slack, notion, gong
    status = Column(String(20), default="pending")  # pending, connected, error, disconnected
    credentials = Column(JSON, default=dict)  # encrypted oauth tokens
    settings = Column(JSON, default=dict)  # webhook URLs, sync preferences
    last_sync_at = Column(DateTime(timezone=True), nullable=True)
    last_error = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    workspace = relationship("Workspace", back_populates="connectors")
