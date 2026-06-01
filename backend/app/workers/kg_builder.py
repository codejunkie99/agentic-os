"""Knowledge Graph Builder — processes raw events into entities and relationships."""

import logging
import uuid
from datetime import datetime
from typing import Optional, Dict, Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.models.event import Event
from app.models.entity import Entity, Relationship, EntityEmbedding

logger = logging.getLogger(__name__)


async def process_event_for_kg(event_id: str, workspace_id: str):
    """Process a raw event and update the knowledge graph.
    
    This is the core pipeline: Event -> Entity extraction -> Relationship linking -> Embeddings.
    """
    async with AsyncSessionLocal() as db:
        try:
            # Get the event
            result = await db.execute(
                select(Event).where(Event.id == uuid.UUID(event_id))
            )
            event = result.scalar_one_or_none()
            if not event:
                logger.warning(f"Event {event_id} not found")
                return
            
            ws_id = uuid.UUID(workspace_id)
            
            # Extract entity from event
            entity = await extract_entity_from_event(event, ws_id, db)
            if entity:
                await db.flush()  # Get entity ID
                
                # Extract relationships
                await extract_relationships(event, entity, ws_id, db)
                
                # Generate embeddings
                await generate_entity_embedding(entity, db)
                
                # Mark event as processed
                event.processed = True
                await db.commit()
                
                logger.info(f"Processed event {event_id} -> entity {entity.id} ({entity.entity_type})")
            else:
                # Mark as processed even if no entity (we don't need to retry)
                event.processed = True
                await db.commit()
                
        except Exception as e:
            logger.error(f"Error processing event {event_id} for KG: {e}", exc_info=True)
            await db.rollback()
            # Mark error
            try:
                result = await db.execute(
                    select(Event).where(Event.id == uuid.UUID(event_id))
                )
                event = result.scalar_one_or_none()
                if event:
                    event.processing_error = str(e)[:500]
                    await db.commit()
            except Exception:
                pass


async def extract_entity_from_event(event: Event, workspace_id: uuid.UUID, db: AsyncSession) -> Optional[Entity]:
    """Extract or update an entity from a raw event.
    
    Returns the entity if one was created/updated, None if the event type doesn't map to an entity.
    """
    source_system = event.source_system
    object_type = event.object_type
    
    # Map object types to entity types
    type_mapping = {
        "ticket": "ticket",
        "issue": "ticket",
        "pull_request": "pull_request",
        "pr": "pull_request",
        "commit": "commit",
        "message": "message",
        "comment": "comment",
        "sprint": "sprint_goal",
        "cycle": "sprint_goal",
        "project": "project",
        "spec": "spec",
    }
    
    entity_type = type_mapping.get(object_type)
    if not entity_type:
        return None
    
    # Check if entity already exists
    result = await db.execute(
        select(Entity).where(
            Entity.workspace_id == workspace_id,
            Entity.source_system == source_system,
            Entity.source_id == event.object_id,
            Entity.valid_to == None,  # Currently valid
        )
    )
    existing = result.scalar_one_or_none()
    
    if existing and event.action == "updated":
        # Update existing entity
        existing.name = event.title or existing.name
        existing.description = event.body or existing.description
        existing.url = event.url or existing.url
        existing.updated_at = datetime.utcnow()
        return existing
    
    elif existing and event.action in ("deleted", "closed"):
        # Mark as no longer valid
        existing.valid_to = datetime.utcnow()
        existing.attributes = {**(existing.attributes or {}), "final_state": event.action}
        return existing
    
    elif existing:
        # Duplicate or no-op
        return existing
    
    # Create new entity
    entity = Entity(
        workspace_id=workspace_id,
        entity_type=entity_type,
        source_system=source_system,
        source_id=event.object_id,
        name=event.title or f"{entity_type} {event.object_id[:8]}",
        description=event.body,
        url=event.url,
        valid_from=datetime.utcnow(),
        attributes={
            "action": event.action,
            "actor": event.actor_id,
            "initial_state": _infer_state(event.action, entity_type),
        },
        source_event_id=event.id,
        confidence=1.0,  # System-extracted = high confidence
    )
    db.add(entity)
    return entity


def _infer_state(action: str, entity_type: str) -> str:
    """Infer the state of an entity from the action that created it."""
    state_map = {
        "created": "open" if entity_type in ("ticket", "pull_request") else "active",
        "opened": "open",
        "merged": "merged",
        "closed": "closed",
        "pushed": "active",
    }
    return state_map.get(action, "unknown")


async def extract_relationships(event: Event, entity: Entity, workspace_id: uuid.UUID, db: AsyncSession):
    """Extract relationships from an event and its entity.
    
    Tier 1: System-native links (e.g., "Fixes ENG-123" in PR body)
    Tier 2: Regex/NLP extracted
    """
    # Relationship 1: Entity was authored by actor
    if event.actor_id and event.actor_id != "unknown":
        # Find or create person entity
        result = await db.execute(
            select(Entity).where(
                Entity.workspace_id == workspace_id,
                Entity.entity_type == "person",
                Entity.source_id == event.actor_id,
                Entity.valid_to == None,
            )
        )
        person = result.scalar_one_or_none()
        
        if person:
            rel = Relationship(
                workspace_id=workspace_id,
                source_entity_id=person.id,
                target_entity_id=entity.id,
                relation_type="authored",
                extraction_method="system",
                confidence=1.0,
                evidence=f"{event.source_system} event shows {event.actor_id} performed {event.action} on {event.object_type}",
            )
            db.add(rel)
    
    # Relationship 2: Cross-system references in body
    if entity.description:
        await extract_body_references(entity, workspace_id, db)
    
    # Relationship 3: PR -> Ticket linking ("Fixes ENG-123")
    if entity.entity_type == "pull_request" and entity.description:
        import re
        ticket_refs = re.findall(r'(?:fixes|closes|refs?|addresses)\s+([A-Z]+-\d+)', entity.description, re.IGNORECASE)
        for ref in ticket_refs:
            # Find the referenced ticket
            result = await db.execute(
                select(Entity).where(
                    Entity.workspace_id == workspace_id,
                    Entity.entity_type == "ticket",
                    Entity.source_id.ilike(f"%{ref}%"),
                    Entity.valid_to == None,
                )
            )
            ticket = result.scalar_one_or_none()
            if ticket:
                rel = Relationship(
                    workspace_id=workspace_id,
                    source_entity_id=entity.id,
                    target_entity_id=ticket.id,
                    relation_type="implements",
                    extraction_method="regex",
                    confidence=0.9,
                    evidence=f"PR description contains 'Fixes {ref}'",
                )
                db.add(rel)
                logger.info(f"Linked PR {entity.source_id} to ticket {ticket.source_id}")


async def extract_body_references(entity: Entity, workspace_id: uuid.UUID, db: AsyncSession):
    """Extract entity references from body text using simple patterns."""
    if not entity.description:
        return
    
    import re
    
    # Find PR references
    pr_refs = re.findall(r'#(\d+)', entity.description)
    for pr_num in pr_refs[:5]:  # Limit to 5 references
        result = await db.execute(
            select(Entity).where(
                Entity.workspace_id == workspace_id,
                Entity.entity_type == "pull_request",
                Entity.source_id.ilike(f"%{pr_num}%"),
                Entity.valid_to == None,
            )
        )
        ref_entity = result.scalar_one_or_none()
        if ref_entity and ref_entity.id != entity.id:
            rel = Relationship(
                workspace_id=workspace_id,
                source_entity_id=entity.id,
                target_entity_id=ref_entity.id,
                relation_type="references",
                extraction_method="regex",
                confidence=0.7,
                evidence=f"Body text references #{pr_num}",
            )
            db.add(rel)


async def generate_entity_embedding(entity: Entity, db: AsyncSession):
    """Generate vector embedding for an entity."""
    from app.workers.llm_service import generate_embedding
    
    # Build text to embed
    text_parts = [f"{entity.entity_type}: {entity.name}"]
    if entity.description:
        text_parts.append(entity.description[:500])  # Truncate long descriptions
    
    text = " | ".join(text_parts)
    
    try:
        embedding_vector, content_hash = await generate_embedding(text)
        
        # Store embedding
        entity_embedding = EntityEmbedding(
            workspace_id=entity.workspace_id,
            entity_id=entity.id,
            embedding_type="combined",
            embedding=embedding_vector,
            content_hash=content_hash,
        )
        db.add(entity_embedding)
        
    except Exception as e:
        logger.warning(f"Failed to generate embedding for entity {entity.id}: {e}")
