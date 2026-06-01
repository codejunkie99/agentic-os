"""Webhook endpoints for receiving events from source systems."""

import logging
import uuid
from datetime import datetime
from typing import Dict, Any

from fastapi import APIRouter, Request, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.core.config import settings

logger = logging.getLogger(__name__)
router = APIRouter()


async def process_linear_webhook(payload: dict, headers: dict):
    """Process Linear webhook payload and store normalized events."""
    async with AsyncSessionLocal() as db:
        try:
            from app.models.event import Event
            
            action = payload.get("action", "")
            data = payload.get("data", {})
            actor = payload.get("actor", {})
            
            event_type = data.get("type", "")
            event_id = data.get("id", "")
            
            # Map Linear action to canonical action
            action_map = {
                "create": "created",
                "update": "updated",
                "remove": "deleted",
            }
            canonical_action = action_map.get(action, action)
            
            # Map Linear type to canonical object type
            type_map = {
                "Issue": "ticket",
                "IssueComment": "comment",
                "Cycle": "sprint",
                "Project": "project",
            }
            object_type = type_map.get(event_type, event_type.lower())
            
            # Extract workspace from webhook context
            workspace_id = None
            organization_id = data.get("organizationId") or payload.get("organizationId")
            
            # Find workspace by Linear org ID
            from app.models.workspace import Workspace, ConnectorConfig
            from sqlalchemy import select
            
            result = await db.execute(
                select(Workspace).join(ConnectorConfig).where(
                    ConnectorConfig.connector_type == "linear",
                    ConnectorConfig.settings.contains({"organization_id": organization_id}),
                )
            )
            workspace = result.scalar_one_or_none()
            
            if workspace:
                workspace_id = workspace.id
            else:
                logger.warning(f"No workspace found for Linear org: {organization_id}")
                return
            
            event = Event(
                workspace_id=workspace_id,
                actor_id=actor.get("email", actor.get("id", "unknown")),
                actor_type="user",
                action=canonical_action,
                object_type=object_type,
                object_id=event_id,
                source_system="linear",
                source_event_id=payload.get("webhookTimestamp", str(datetime.utcnow().timestamp())),
                title=data.get("title", ""),
                body=data.get("description", "") or payload.get("updatedFrom", {}).get("description", ""),
                url=data.get("url", ""),
                event_timestamp=datetime.utcnow(),
                raw_payload=payload,
            )
            db.add(event)
            await db.commit()
            
            logger.info(f"Stored Linear event: {canonical_action} {object_type} {event_id}")
            
            # Trigger async KG processing
            from app.workers.kg_builder import process_event_for_kg
            await process_event_for_kg(str(event.id), str(workspace_id))
            
        except Exception as e:
            logger.error(f"Error processing Linear webhook: {e}", exc_info=True)
            await db.rollback()


async def process_github_webhook(payload: dict, headers: dict):
    """Process GitHub webhook payload."""
    async with AsyncSessionLocal() as db:
        try:
            from app.models.event import Event
            from app.models.workspace import Workspace, ConnectorConfig
            from sqlalchemy import select
            
            event_type = headers.get("X-GitHub-Event", "")
            delivery_id = headers.get("X-GitHub-Delivery", "")
            
            action = payload.get("action", "")
            
            # Map GitHub events
            if event_type == "pull_request":
                pr_data = payload.get("pull_request", {})
                object_type = "pull_request"
                object_id = str(pr_data.get("id", ""))
                title = pr_data.get("title", "")
                body = pr_data.get("body", "")
                url = pr_data.get("html_url", "")
                actor_id = payload.get("sender", {}).get("login", "unknown")
                
                # Map PR action
                pr_action_map = {
                    "opened": "created",
                    "closed": "merged" if pr_data.get("merged") else "closed",
                    "reopened": "reopened",
                    "edited": "updated",
                }
                canonical_action = pr_action_map.get(action, action)
                
            elif event_type == "pull_request_review":
                review_data = payload.get("review", {})
                pr_data = payload.get("pull_request", {})
                object_type = "pr_review"
                object_id = str(review_data.get("id", ""))
                title = f"Review on PR: {pr_data.get('title', '')}"
                body = review_data.get("body", "")
                url = review_data.get("html_url", "")
                actor_id = payload.get("sender", {}).get("login", "unknown")
                canonical_action = "reviewed"
                
            elif event_type == "push":
                ref = payload.get("ref", "")
                commits = payload.get("commits", [])
                if not commits:
                    return
                object_type = "commit"
                object_id = commits[0].get("id", "")
                title = f"Push to {ref}: {len(commits)} commits"
                body = "\n".join([c.get("message", "") for c in commits[:5]])
                url = payload.get("repository", {}).get("html_url", "")
                actor_id = payload.get("pusher", {}).get("name", "unknown")
                canonical_action = "pushed"
            else:
                return  # Skip unhandled events
            
            # Find workspace by repo
            repo_id = payload.get("repository", {}).get("id")
            result = await db.execute(
                select(Workspace).join(ConnectorConfig).where(
                    ConnectorConfig.connector_type == "github",
                    ConnectorConfig.settings.contains({"repo_ids": [repo_id]}),
                )
            )
            workspace = result.scalar_one_or_none()
            
            if not workspace:
                logger.warning(f"No workspace found for GitHub repo: {repo_id}")
                return
            
            event = Event(
                workspace_id=workspace.id,
                actor_id=actor_id,
                actor_type="user",
                action=canonical_action,
                object_type=object_type,
                object_id=object_id,
                source_system="github",
                source_event_id=delivery_id,
                title=title,
                body=body,
                url=url,
                event_timestamp=datetime.utcnow(),
                raw_payload=payload,
            )
            db.add(event)
            await db.commit()
            
            logger.info(f"Stored GitHub event: {canonical_action} {object_type} {object_id}")
            
            from app.workers.kg_builder import process_event_for_kg
            await process_event_for_kg(str(event.id), str(workspace.id))
            
        except Exception as e:
            logger.error(f"Error processing GitHub webhook: {e}", exc_info=True)
            await db.rollback()


@router.post("/linear")
async def linear_webhook(request: Request, background_tasks: BackgroundTasks):
    """Receive Linear webhooks."""
    payload = await request.json()
    headers = dict(request.headers)
    background_tasks.add_task(process_linear_webhook, payload, headers)
    return {"status": "received"}


@router.post("/github")
async def github_webhook(request: Request, background_tasks: BackgroundTasks):
    """Receive GitHub webhooks."""
    payload = await request.json()
    headers = dict(request.headers)
    background_tasks.add_task(process_github_webhook, payload, headers)
    return {"status": "received"}


@router.get("/{connector_type}/callback")
async def oauth_callback(
    connector_type: str,
    code: str,
    state: str,
):
    """Handle OAuth callback from source systems."""
    # This is simplified — in production, exchange code for token
    logger.info(f"OAuth callback for {connector_type}, workspace={state}")
    
    # Store the auth code (in production, exchange for access token)
    async with AsyncSessionLocal() as db:
        from app.models.workspace import ConnectorConfig
        from sqlalchemy import select
        
        result = await db.execute(
            select(ConnectorConfig).where(
                ConnectorConfig.workspace_id == uuid.UUID(state),
                ConnectorConfig.connector_type == connector_type,
            )
        )
        config = result.scalar_one_or_none()
        if config:
            config.status = "connected"
            config.credentials = {"auth_code": code, "status": "pending_token_exchange"}
            await db.commit()
    
    return {"status": "connected", "connector": connector_type}


@router.post("/slack")
async def slack_webhook(request: Request):
    """Receive Slack interactive events (button clicks, etc.)."""
    payload = await request.json()
    
    # Handle URL verification
    if payload.get("type") == "url_verification":
        return {"challenge": payload.get("challenge")}
    
    # Handle interactive events (button clicks)
    if payload.get("type") == "block_actions":
        actions = payload.get("actions", [])
        for action in actions:
            action_id = action.get("action_id", "")
            if action_id.startswith("drift_"):
                # Handle drift action (approve/reject/modify)
                await handle_slack_action(action_id, payload)
    
    return {"status": "ok"}


async def handle_slack_action(action_id: str, payload: dict):
    """Process Slack action (approve/reject/modify)."""
    parts = action_id.split("_")
    if len(parts) < 3:
        return
    
    drift_id = parts[1]
    action = parts[2]  # approve, reject, modify
    
    async with AsyncSessionLocal() as db:
        from app.models.drift import DriftDetection
        from sqlalchemy import select
        
        result = await db.execute(
            select(DriftDetection).where(DriftDetection.id == uuid.UUID(drift_id))
        )
        drift = result.scalar_one_or_none()
        if drift:
            drift.human_feedback = "confirmed" if action == "approve" else "dismissed"
            drift.feedback_reason = f"Slack action: {action}"
            drift.feedback_at = datetime.utcnow()
            drift.feedback_by = payload.get("user", {}).get("id", "unknown")
            drift.status = "resolved" if action == "approve" else "dismissed"
            await db.commit()
            
            logger.info(f"Drift {drift_id} marked as {drift.status} via Slack")
