"""Drift detection API routes."""

import uuid
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func

from app.core.database import get_db
from app.models.drift import DriftDetection

router = APIRouter()


@router.get("/{workspace_id}/drifts", response_model=List[dict])
async def list_drifts(
    workspace_id: str,
    status: Optional[str] = None,
    severity: Optional[str] = None,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
):
    """List drift detections for a workspace."""
    query = select(DriftDetection).where(
        DriftDetection.workspace_id == uuid.UUID(workspace_id)
    ).order_by(desc(DriftDetection.created_at))
    
    if status:
        query = query.where(DriftDetection.status == status)
    if severity:
        query = query.where(DriftDetection.severity == severity)
    
    query = query.limit(limit)
    result = await db.execute(query)
    drifts = result.scalars().all()
    
    return [
        {
            "id": str(d.id),
            "drift_type": d.drift_type,
            "severity": d.severity,
            "description": d.drift_description,
            "confidence": d.confidence,
            "detection_method": d.detection_method,
            "status": d.status,
            "expected_state": d.expected_state,
            "observed_state": d.observed_state,
            "evidence": d.evidence,
            "human_feedback": d.human_feedback,
            "created_at": d.created_at.isoformat() if d.created_at else None,
        }
        for d in drifts
    ]


@router.get("/{workspace_id}/drifts/{drift_id}", response_model=dict)
async def get_drift(
    workspace_id: str,
    drift_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get a single drift detection with full detail."""
    result = await db.execute(
        select(DriftDetection).where(
            DriftDetection.workspace_id == uuid.UUID(workspace_id),
            DriftDetection.id == uuid.UUID(drift_id),
        )
    )
    d = result.scalar_one_or_none()
    if not d:
        raise HTTPException(status_code=404, detail="Drift detection not found")
    
    return {
        "id": str(d.id),
        "drift_type": d.drift_type,
        "severity": d.severity,
        "drift_description": d.drift_description,
        "expected_state": d.expected_state,
        "observed_state": d.observed_state,
        "evidence": d.evidence,
        "reasoning_trace": d.reasoning_trace,
        "confidence": d.confidence,
        "detection_method": d.detection_method,
        "status": d.status,
        "human_feedback": d.human_feedback,
        "feedback_reason": d.feedback_reason,
        "created_at": d.created_at.isoformat() if d.created_at else None,
    }


@router.post("/{workspace_id}/drifts/{drift_id}/feedback")
async def submit_feedback(
    workspace_id: str,
    drift_id: str,
    feedback: str,  # confirmed, dismissed, false_positive
    reason: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """Submit human feedback on a drift detection."""
    result = await db.execute(
        select(DriftDetection).where(
            DriftDetection.workspace_id == uuid.UUID(workspace_id),
            DriftDetection.id == uuid.UUID(drift_id),
        )
    )
    drift = result.scalar_one_or_none()
    if not drift:
        raise HTTPException(status_code=404, detail="Drift detection not found")
    
    from datetime import datetime
    drift.human_feedback = feedback
    drift.feedback_reason = reason
    drift.feedback_at = datetime.utcnow()
    
    if feedback == "confirmed":
        drift.status = "acknowledged"
    elif feedback in ("dismissed", "false_positive"):
        drift.status = "dismissed"
    
    await db.commit()
    
    return {"status": "ok", "drift_id": drift_id, "feedback": feedback}


@router.get("/{workspace_id}/drifts/stats", response_model=dict)
async def drift_stats(
    workspace_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get drift detection statistics."""
    # Total drifts
    result = await db.execute(
        select(func.count()).where(
            DriftDetection.workspace_id == uuid.UUID(workspace_id)
        )
    )
    total = result.scalar()
    
    # By status
    result = await db.execute(
        select(DriftDetection.status, func.count())
        .where(DriftDetection.workspace_id == uuid.UUID(workspace_id))
        .group_by(DriftDetection.status)
    )
    by_status = {row[0]: row[1] for row in result.all()}
    
    # By severity
    result = await db.execute(
        select(DriftDetection.severity, func.count())
        .where(DriftDetection.workspace_id == uuid.UUID(workspace_id))
        .group_by(DriftDetection.severity)
    )
    by_severity = {row[0]: row[1] for row in result.all()}
    
    # Feedback statistics
    result = await db.execute(
        select(DriftDetection.human_feedback, func.count())
        .where(
            DriftDetection.workspace_id == uuid.UUID(workspace_id),
            DriftDetection.human_feedback != None,
        )
        .group_by(DriftDetection.human_feedback)
    )
    feedback = {row[0]: row[1] for row in result.all()}
    
    return {
        "total": total,
        "by_status": by_status,
        "by_severity": by_severity,
        "feedback": feedback,
        "precision": _calculate_precision(feedback),
    }


def _calculate_precision(feedback: dict) -> Optional[float]:
    """Calculate precision from feedback."""
    confirmed = feedback.get("confirmed", 0)
    dismissed = feedback.get("dismissed", 0)
    false_positive = feedback.get("false_positive", 0)
    total_feedback = confirmed + dismissed + false_positive
    if total_feedback == 0:
        return None
    return round(confirmed / total_feedback, 3)
