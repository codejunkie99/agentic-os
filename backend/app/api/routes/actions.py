"""Action management API routes."""

import uuid
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from app.core.database import get_db
from app.models.action import Action

router = APIRouter()


@router.get("/{workspace_id}/actions", response_model=List[dict])
async def list_actions(
    workspace_id: str,
    status: Optional[str] = None,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
):
    """List actions for a workspace."""
    query = select(Action).where(
        Action.workspace_id == uuid.UUID(workspace_id)
    ).order_by(desc(Action.created_at))
    
    if status:
        query = query.where(Action.status == status)
    
    query = query.limit(limit)
    result = await db.execute(query)
    actions = result.scalars().all()
    
    return [
        {
            "id": str(a.id),
            "action_type": a.action_type,
            "title": a.title,
            "status": a.status,
            "draft_content": a.draft_content[:300] + "..." if a.draft_content and len(a.draft_content) > 300 else a.draft_content,
            "slack_channel": a.slack_channel,
            "approved_by": a.approved_by,
            "created_at": a.created_at.isoformat() if a.created_at else None,
        }
        for a in actions
    ]


@router.post("/{workspace_id}/actions/{action_id}/approve")
async def approve_action(
    workspace_id: str,
    action_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Approve a pending action."""
    result = await db.execute(
        select(Action).where(
            Action.workspace_id == uuid.UUID(workspace_id),
            Action.id == uuid.UUID(action_id),
        )
    )
    action = result.scalar_one_or_none()
    if not action:
        raise HTTPException(status_code=404, detail="Action not found")
    
    action.status = "approved"
    from datetime import datetime
    action.approved_at = datetime.utcnow()
    await db.commit()
    
    return {"status": "approved", "action_id": action_id}


@router.post("/{workspace_id}/actions/{action_id}/reject")
async def reject_action(
    workspace_id: str,
    action_id: str,
    reason: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """Reject a pending action."""
    result = await db.execute(
        select(Action).where(
            Action.workspace_id == uuid.UUID(workspace_id),
            Action.id == uuid.UUID(action_id),
        )
    )
    action = result.scalar_one_or_none()
    if not action:
        raise HTTPException(status_code=404, detail="Action not found")
    
    action.status = "rejected"
    action.approval_notes = reason
    await db.commit()
    
    return {"status": "rejected", "action_id": action_id}
