"""Intent Extractor — parses intent sources into structured intent records."""

import logging
import uuid
import hashlib
from datetime import datetime
from typing import Optional, Dict, Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.models.event import Event
from app.models.intent import Intent, IntentSource

logger = logging.getLogger(__name__)


async def extract_intent_from_sprint_goal(
    workspace_id: uuid.UUID,
    cycle_name: str,
    cycle_description: str,
    cycle_id: str,
    source_system: str = "linear",
) -> Optional[Intent]:
    """Extract structured intent from a sprint/cycle goal.
    
    This is the primary intent source for v1 — sprint goals from Linear.
    """
    async with AsyncSessionLocal() as db:
        try:
            # Check if we already have this source
            source_hash = hashlib.sha256(
                f"{cycle_name}:{cycle_description}".encode()
            ).hexdigest()
            
            result = await db.execute(
                select(IntentSource).where(
                    IntentSource.workspace_id == workspace_id,
                    IntentSource.source_system == source_system,
                    IntentSource.source_id == cycle_id,
                )
            )
            existing_source = result.scalar_one_or_none()
            
            if existing_source:
                # Check if content changed
                if existing_source.source_hash == source_hash:
                    logger.info(f"Sprint goal {cycle_id} unchanged, skipping")
                    return None
                else:
                    # Mark old version as expired
                    existing_source.valid_to = datetime.utcnow()
            
            # Parse the intent using simple heuristics
            parsed = _parse_sprint_description(cycle_description or cycle_name)
            
            # Create intent source
            intent_source = IntentSource(
                workspace_id=workspace_id,
                source_type="sprint_goal",
                source_system=source_system,
                source_id=cycle_id,
                title=cycle_name,
                raw_text=cycle_description or cycle_name,
                parsed_intent=parsed,
                source_hash=source_hash,
                hierarchy_level="team",
                valid_from=datetime.utcnow(),
            )
            db.add(intent_source)
            await db.flush()
            
            # Create structured intent
            intent = Intent(
                workspace_id=workspace_id,
                source_id=intent_source.id,
                intent_type="sprint_goal",
                description=cycle_name,
                requirements=parsed.get("requirements", []),
                success_criteria=parsed.get("success_criteria", []),
                extraction_confidence=parsed.get("confidence", 0.8),
                extraction_method="api" if cycle_description else "regex",
                status="active",
            )
            db.add(intent)
            await db.commit()
            
            logger.info(f"Extracted intent from sprint goal: {cycle_name}")
            return intent
            
        except Exception as e:
            logger.error(f"Error extracting intent from sprint: {e}", exc_info=True)
            await db.rollback()
            return None


def _parse_sprint_description(description: str) -> Dict[str, Any]:
    """Parse a sprint description into structured intent.
    
    Simple heuristic parsing — in production, use LLM for this.
    """
    result = {
        "requirements": [],
        "success_criteria": [],
        "confidence": 0.8,
    }
    
    if not description:
        return result
    
    # Split by common delimiters
    parts = description.split("\n")
    
    for part in parts:
        part = part.strip()
        if not part:
            continue
        
        # Check for checkboxes / list items
        if part.startswith("- ") or part.startswith("* "):
            item = part[2:].strip()
            if any(kw in item.lower() for kw in ("complete", "finish", "deliver", "ship")):
                result["success_criteria"].append(item)
            else:
                result["requirements"].append(item)
        elif part.startswith("[ ]") or part.startswith("[x]"):
            item = part[3:].strip()
            result["requirements"].append(item)
        elif len(part) > 10:  # Substantive line
            # Try to identify if it's a goal or requirement
            if any(kw in part.lower() for kw in ("goal:", "objective:", "aim:")):
                pass  # This is the main description, already captured
            elif any(kw in part.lower() for kw in ("must", "should", "need to", "implement", "fix", "build")):
                result["requirements"].append(part)
    
    # If no requirements extracted, use the whole description
    if not result["requirements"]:
        result["requirements"] = [description[:200]]
        result["confidence"] = 0.6  # Lower confidence for fuzzy parsing
    
    # Default success criteria
    if not result["success_criteria"]:
        result["success_criteria"] = ["All sprint items completed and reviewed"]
    
    return result


async def sync_linear_cycles_to_intents(workspace_id: uuid.UUID, linear_api_key: str):
    """Sync Linear cycles/sprints to intent sources.
    
    This would call the Linear API in production. For now, creates a placeholder.
    """
    # In production, this fetches cycles from Linear API:
    # query { cycles { nodes { id name description } } }
    
    # For demo purposes, create a sample intent
    await extract_intent_from_sprint_goal(
        workspace_id=workspace_id,
        cycle_name="Sprint 23: Auth Refactor & Onboarding Flow",
        cycle_description="""Goal: Improve authentication reliability and simplify onboarding
        
- Implement JWT-based auth with refresh tokens
- Fix OAuth redirect loop on mobile browsers  
- Build onboarding wizard for new team invites
- Update API documentation for auth endpoints
- Must maintain backward compatibility with existing sessions""",
        cycle_id="cycle_demo_001",
        source_system="linear",
    )
    
    logger.info(f"Synced Linear cycles to intents for workspace {workspace_id}")
