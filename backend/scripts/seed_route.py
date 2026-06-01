"""FastAPI route for seeding demo data via API."""

import uuid
import sys
import os

# Add parent to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import select
from fastapi import APIRouter, HTTPException

from app.core.database import AsyncSessionLocal, init_db
from app.models.workspace import Workspace

router = APIRouter()


@router.post("/{workspace_id}/seed")
async def seed_workspace_endpoint(workspace_id: str):
    """Seed a workspace with demo data for UI testing."""
    try:
        ws_uuid = uuid.UUID(workspace_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid workspace ID")
    
    # Validate workspace exists
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Workspace).where(Workspace.id == ws_uuid)
        )
        workspace = result.scalar_one_or_none()
        if not workspace:
            raise HTTPException(status_code=404, detail="Workspace not found")
    
    # Import and run seeder
    from scripts.seed_demo import seed_workspace
    await seed_workspace(workspace_id)
    
    return {"status": "seeded", "workspace_id": workspace_id}
