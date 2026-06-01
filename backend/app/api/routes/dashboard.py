"""Dashboard data aggregation API."""

import uuid
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc

from app.core.database import get_db
from app.models.event import Event
from app.models.entity import Entity
from app.models.drift import DriftDetection
from app.models.action import Action
from app.models.workspace import ConnectorConfig

router = APIRouter()


@router.get("/{workspace_id}/overview", response_model=dict)
async def dashboard_overview(
    workspace_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get dashboard overview metrics."""
    ws_id = uuid.UUID(workspace_id)
    
    # Event counts
    result = await db.execute(
        select(func.count()).where(Event.workspace_id == ws_id)
    )
    total_events = result.scalar()
    
    # Events in last 24h
    result = await db.execute(
        select(func.count()).where(
            Event.workspace_id == ws_id,
            Event.event_timestamp >= datetime.utcnow() - timedelta(hours=24),
        )
    )
    events_24h = result.scalar()
    
    # Entity counts
    result = await db.execute(
        select(Entity.entity_type, func.count())
        .where(Entity.workspace_id == ws_id, Entity.valid_to == None)
        .group_by(Entity.entity_type)
    )
    entity_counts = {row[0]: row[1] for row in result.all()}
    
    # Drift detections
    result = await db.execute(
        select(DriftDetection.status, func.count())
        .where(DriftDetection.workspace_id == ws_id)
        .group_by(DriftDetection.status)
    )
    drift_by_status = {row[0]: row[1] for row in result.all()}
    
    # Recent drifts (last 7 days)
    result = await db.execute(
        select(func.count()).where(
            DriftDetection.workspace_id == ws_id,
            DriftDetection.created_at >= datetime.utcnow() - timedelta(days=7),
        )
    )
    drifts_7d = result.scalar()
    
    # Connector status
    result = await db.execute(
        select(ConnectorConfig).where(ConnectorConfig.workspace_id == ws_id)
    )
    connectors = result.scalars().all()
    
    # Recent activity feed
    result = await db.execute(
        select(Event)
        .where(Event.workspace_id == ws_id)
        .order_by(desc(Event.event_timestamp))
        .limit(10)
    )
    recent_events = result.scalars().all()
    
    return {
        "workspace_id": workspace_id,
        "events": {
            "total": total_events,
            "last_24h": events_24h,
        },
        "entities": entity_counts,
        "drift_detections": {
            "by_status": drift_by_status,
            "last_7d": drifts_7d,
        },
        "connectors": [
            {
                "id": str(c.id),
                "type": c.connector_type,
                "status": c.status,
                "last_sync": c.last_sync_at.isoformat() if c.last_sync_at else None,
            }
            for c in connectors
        ],
        "recent_activity": [
            {
                "id": str(e.id),
                "action": e.action,
                "object_type": e.object_type,
                "object_id": e.object_id,
                "source": e.source_system,
                "title": e.title,
                "timestamp": e.event_timestamp.isoformat() if e.event_timestamp else None,
            }
            for e in recent_events
        ],
    }


@router.get("/{workspace_id}/graph-summary", response_model=dict)
async def graph_summary(
    workspace_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get knowledge graph summary for visualization."""
    ws_id = uuid.UUID(workspace_id)
    
    # Entity counts by type
    result = await db.execute(
        select(Entity.entity_type, func.count())
        .where(Entity.workspace_id == ws_id, Entity.valid_to == None)
        .group_by(Entity.entity_type)
    )
    nodes = [
        {"type": row[0], "count": row[1]}
        for row in result.all()
    ]
    
    # Top relationship types
    from app.models.entity import Relationship
    result = await db.execute(
        select(Relationship.relation_type, func.count())
        .where(Relationship.workspace_id == ws_id, Relationship.valid_to == None)
        .group_by(Relationship.relation_type)
        .order_by(desc(func.count()))
        .limit(10)
    )
    edges = [
        {"type": row[0], "count": row[1]}
        for row in result.all()
    ]
    
    # Recent entities
    result = await db.execute(
        select(Entity)
        .where(Entity.workspace_id == ws_id)
        .order_by(desc(Entity.created_at))
        .limit(20)
    )
    recent_entities = result.scalars().all()
    
    return {
        "total_entities": sum(n["count"] for n in nodes),
        "total_relationships": sum(e["count"] for e in edges),
        "node_types": nodes,
        "edge_types": edges,
        "recent_nodes": [
            {
                "id": str(e.id),
                "type": e.entity_type,
                "name": e.name,
                "source": e.source_system,
            }
            for e in recent_entities
        ],
    }
