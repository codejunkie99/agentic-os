"""Event query API routes."""

import uuid
from typing import Optional, List
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func

from app.core.database import get_db
from app.models.event import Event

router = APIRouter()


@router.get("/{workspace_id}/events", response_model=List[dict])
async def list_events(
    workspace_id: str,
    source_system: Optional[str] = Query(None),
    object_type: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    """List events for a workspace with optional filtering."""
    query = select(Event).where(
        Event.workspace_id == uuid.UUID(workspace_id)
    ).order_by(desc(Event.event_timestamp))
    
    if source_system:
        query = query.where(Event.source_system == source_system)
    if object_type:
        query = query.where(Event.object_type == object_type)
    
    query = query.limit(limit).offset(offset)
    result = await db.execute(query)
    events = result.scalars().all()
    
    return [
        {
            "id": str(e.id),
            "actor_id": e.actor_id,
            "action": e.action,
            "object_type": e.object_type,
            "object_id": e.object_id,
            "source_system": e.source_system,
            "title": e.title,
            "body": e.body[:200] + "..." if e.body and len(e.body) > 200 else e.body,
            "url": e.url,
            "event_timestamp": e.event_timestamp.isoformat() if e.event_timestamp else None,
            "processed": e.processed,
        }
        for e in events
    ]


@router.get("/{workspace_id}/events/stats", response_model=dict)
async def event_stats(
    workspace_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get event statistics for a workspace."""
    # Total events
    result = await db.execute(
        select(func.count()).where(Event.workspace_id == uuid.UUID(workspace_id))
    )
    total = result.scalar()
    
    # By source system
    result = await db.execute(
        select(Event.source_system, func.count())
        .where(Event.workspace_id == uuid.UUID(workspace_id))
        .group_by(Event.source_system)
    )
    by_source = {row[0]: row[1] for row in result.all()}
    
    # By object type
    result = await db.execute(
        select(Event.object_type, func.count())
        .where(Event.workspace_id == uuid.UUID(workspace_id))
        .group_by(Event.object_type)
    )
    by_type = {row[0]: row[1] for row in result.all()}
    
    # Unprocessed events
    result = await db.execute(
        select(func.count()).where(
            Event.workspace_id == uuid.UUID(workspace_id),
            Event.processed == False,
        )
    )
    unprocessed = result.scalar()
    
    return {
        "total": total,
        "unprocessed": unprocessed,
        "by_source": by_source,
        "by_type": by_type,
    }
