"""Workspace management API routes."""

import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.models.workspace import Workspace, ConnectorConfig

router = APIRouter()


@router.post("/", response_model=dict)
async def create_workspace(name: str, slug: str, db: AsyncSession = Depends(get_db)):
    """Create a new workspace."""
    workspace = Workspace(name=name, slug=slug, settings={})
    db.add(workspace)
    await db.commit()
    await db.refresh(workspace)
    return {
        "id": str(workspace.id),
        "name": workspace.name,
        "slug": workspace.slug,
        "status": workspace.status,
        "created_at": workspace.created_at.isoformat() if workspace.created_at else None,
    }


@router.get("/{workspace_id}", response_model=dict)
async def get_workspace(workspace_id: str, db: AsyncSession = Depends(get_db)):
    """Get workspace by ID."""
    result = await db.execute(select(Workspace).where(Workspace.id == uuid.UUID(workspace_id)))
    workspace = result.scalar_one_or_none()
    if not workspace:
        raise HTTPException(status_code=404, detail="Workspace not found")
    
    # Count related entities
    from app.models.event import Event
    from app.models.entity import Entity
    from app.models.drift import DriftDetection
    
    event_count = await db.execute(
        select(Event).where(Event.workspace_id == workspace.id)
    )
    entity_count = await db.execute(
        select(Entity).where(Entity.workspace_id == workspace.id)
    )
    drift_count = await db.execute(
        select(DriftDetection).where(DriftDetection.workspace_id == workspace.id)
    )
    
    return {
        "id": str(workspace.id),
        "name": workspace.name,
        "slug": workspace.slug,
        "status": workspace.status,
        "settings": workspace.settings,
        "stats": {
            "events": len(event_count.scalars().all()),
            "entities": len(entity_count.scalars().all()),
            "drift_detections": len(drift_count.scalars().all()),
            "connectors": len(workspace.connectors),
        },
        "connectors": [
            {
                "id": str(c.id),
                "type": c.connector_type,
                "status": c.status,
                "last_sync_at": c.last_sync_at.isoformat() if c.last_sync_at else None,
            }
            for c in workspace.connectors
        ],
        "created_at": workspace.created_at.isoformat() if workspace.created_at else None,
    }


@router.get("/", response_model=List[dict])
async def list_workspaces(db: AsyncSession = Depends(get_db)):
    """List all workspaces."""
    result = await db.execute(select(Workspace))
    workspaces = result.scalars().all()
    return [
        {
            "id": str(w.id),
            "name": w.name,
            "slug": w.slug,
            "status": w.status,
            "created_at": w.created_at.isoformat() if w.created_at else None,
        }
        for w in workspaces
    ]
