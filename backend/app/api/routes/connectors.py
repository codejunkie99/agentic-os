"""Connector configuration and OAuth routes."""

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.core.config import settings
from app.models.workspace import Workspace, ConnectorConfig

router = APIRouter()


CONNECTOR_OAUTH_URLS = {
    "linear": "https://linear.app/oauth/authorize",
    "github": "https://github.com/login/oauth/authorize",
    "slack": "https://slack.com/oauth/v2/authorize",
    "notion": "https://api.notion.com/v1/oauth/authorize",
}

CONNECTOR_SCOPES = {
    "linear": "read,write,issues,comments",
    "github": "repo,read:org,read:user",
    "slack": "chat:write,channels:read,im:read,users:read,reactions:read",
    "notion": "read_content",
}


@router.post("/{workspace_id}/connect", response_model=dict)
async def connect_connector(
    workspace_id: str,
    connector_type: str,
    db: AsyncSession = Depends(get_db),
):
    """Start OAuth flow for a connector. Returns the authorization URL."""
    # Validate workspace
    result = await db.execute(select(Workspace).where(Workspace.id == uuid.UUID(workspace_id)))
    workspace = result.scalar_one_or_none()
    if not workspace:
        raise HTTPException(status_code=404, detail="Workspace not found")
    
    # Validate connector type
    if connector_type not in CONNECTOR_OAUTH_URLS:
        raise HTTPException(status_code=400, detail=f"Unsupported connector: {connector_type}")
    
    # Check/create connector config
    result = await db.execute(
        select(ConnectorConfig).where(
            ConnectorConfig.workspace_id == workspace.id,
            ConnectorConfig.connector_type == connector_type,
        )
    )
    config = result.scalar_one_or_none()
    if not config:
        config = ConnectorConfig(
            workspace_id=workspace.id,
            connector_type=connector_type,
            status="pending",
        )
        db.add(config)
        await db.commit()
    
    # Build OAuth URL
    client_id_key = f"{connector_type.upper()}_CLIENT_ID"
    client_id = getattr(settings, client_id_key, None)
    
    if not client_id:
        raise HTTPException(status_code=500, detail=f"Connector {connector_type} not configured")
    
    redirect_uri = f"{settings.WEBHOOK_BASE_URL}/webhooks/{connector_type}/callback"
    
    scopes = CONNECTOR_SCOPES[connector_type]
    
    if connector_type == "slack":
        # Slack uses user_scope for bot
        auth_url = (
            f"{CONNECTOR_OAUTH_URLS[connector_type]}"
            f"?client_id={client_id}"
            f"&scope={scopes}"
            f"&redirect_uri={redirect_uri}"
            f"&state={workspace_id}"
        )
    else:
        auth_url = (
            f"{CONNECTOR_OAUTH_URLS[connector_type]}"
            f"?client_id={client_id}"
            f"&scope={scopes}"
            f"&redirect_uri={redirect_uri}"
            f"&state={workspace_id}"
        )
    
    return {
        "connector_id": str(config.id),
        "connector_type": connector_type,
        "status": config.status,
        "auth_url": auth_url,
    }


@router.get("/{workspace_id}/status", response_model=list)
async def list_connectors(
    workspace_id: str,
    db: AsyncSession = Depends(get_db),
):
    """List all connectors for a workspace."""
    result = await db.execute(
        select(ConnectorConfig).where(ConnectorConfig.workspace_id == uuid.UUID(workspace_id))
    )
    connectors = result.scalars().all()
    return [
        {
            "id": str(c.id),
            "type": c.connector_type,
            "status": c.status,
            "last_sync_at": c.last_sync_at.isoformat() if c.last_sync_at else None,
            "last_error": c.last_error,
            "created_at": c.created_at.isoformat() if c.created_at else None,
        }
        for c in connectors
    ]


@router.post("/{workspace_id}/disconnect/{connector_type}", response_model=dict)
async def disconnect_connector(
    workspace_id: str,
    connector_type: str,
    db: AsyncSession = Depends(get_db),
):
    """Disconnect a connector."""
    result = await db.execute(
        select(ConnectorConfig).where(
            ConnectorConfig.workspace_id == uuid.UUID(workspace_id),
            ConnectorConfig.connector_type == connector_type,
        )
    )
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail="Connector not found")
    
    config.status = "disconnected"
    config.credentials = {}
    await db.commit()
    
    return {"status": "disconnected", "connector_type": connector_type}
