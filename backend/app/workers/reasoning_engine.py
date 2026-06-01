"""Reasoning Engine — OODA loop implementation for drift detection.

The core closed-loop system:
1. OBSERVE: Collect events from ingestion
2. ORIENT: Build context from knowledge graph
3. DECIDE: Compare intent vs. reality using multi-layer detection
4. ACT: Generate actionable alerts
5. LEARN: Capture feedback for improvement
"""

import logging
import uuid
from datetime import datetime
from typing import List, Dict, Optional, Any

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.event import Event
from app.models.entity import Entity, Relationship
from app.models.intent import Intent, IntentSource
from app.models.drift import DriftDetection
from app.models.action import Action
from app.workers.llm_service import detect_drift_with_llm

logger = logging.getLogger(__name__)


class ReasoningEngine:
    """OODA reasoning engine for drift detection."""
    
    def __init__(self, workspace_id: uuid.UUID):
        self.workspace_id = workspace_id
        self.confidence_threshold = settings.DRIFT_CONFIDENCE_THRESHOLD
    
    async def run_scheduled_check(self):
        """Run a scheduled drift detection pass.
        
        Steps:
        1. Load active intents
        2. For each intent, gather evidence from KG
        3. Run 3-layer drift detection
        4. Create drift detections for high-confidence findings
        5. Create actions for critical/high drifts
        """
        async with AsyncSessionLocal() as db:
            # Get active intents
            result = await db.execute(
                select(Intent).where(
                    Intent.workspace_id == self.workspace_id,
                    Intent.status == "active",
                    Intent.valid_to == None,
                )
            )
            intents = result.scalars().all()
            
            logger.info(f"Running drift check for workspace {self.workspace_id}: {len(intents)} active intents")
            
            drift_count = 0
            for intent in intents:
                # Layer 1: Rule-based detection
                rule_drift = await self._rule_based_check(intent, db)
                if rule_drift and rule_drift["confidence"] >= self.confidence_threshold:
                    await self._create_drift_detection(intent, rule_drift, "rule_based", db)
                    drift_count += 1
                    continue
                
                # Layer 2: Evidence-based detection (if rule-based didn't trigger)
                evidence_drift = await self._evidence_based_check(intent, db)
                if evidence_drift and evidence_drift["confidence"] >= self.confidence_threshold:
                    await self._create_drift_detection(intent, evidence_drift, "hybrid", db)
                    drift_count += 1
                    continue
                
                # Layer 3: LLM-based (expensive, only for high-priority intents)
                if intent.priority in ("critical", "high") and intent.extraction_confidence > 0.8:
                    llm_drift = await self._llm_based_check(intent, db)
                    if llm_drift and llm_drift["confidence"] >= self.confidence_threshold:
                        await self._create_drift_detection(intent, llm_drift, "llm", db)
                        drift_count += 1
            
            await db.commit()
            logger.info(f"Drift check complete: {drift_count} drifts detected")
    
    async def _rule_based_check(self, intent: Intent, db: AsyncSession) -> Optional[Dict[str, Any]]:
        """Layer 1: Fast rule-based drift detection.
        
        Rules:
        - Sprint goal has no linked tickets
        - Intent deadline passed but status still active
        - Linked tickets are all closed but intent not marked complete
        """
        rules_triggered = []
        evidence = []
        
        # Rule: Deadline passed but intent still active
        if intent.deadline and intent.deadline < datetime.utcnow():
            result = await db.execute(
                select(Entity).where(
                    Entity.workspace_id == self.workspace_id,
                    Entity.id.in_(intent.linked_entity_ids or []),
                    Entity.valid_to == None,
                )
            )
            linked = result.scalars().all()
            
            open_items = [e for e in linked if e.attributes.get("state") in ("open", "in_progress")]
            if open_items:
                rules_triggered.append("deadline_passed_with_open_items")
                evidence.append({
                    "type": "supporting",
                    "source": "intent",
                    "excerpt": f"Deadline {intent.deadline.isoformat()} passed, {len(open_items)} items still open",
                })
        
        # Rule: Sprint goal with no linked tickets
        if intent.intent_type == "sprint_goal":
            if not intent.linked_entity_ids:
                # Find tickets in the sprint
                result = await db.execute(
                    select(Entity).where(
                        Entity.workspace_id == self.workspace_id,
                        Entity.entity_type == "ticket",
                        Entity.valid_to == None,
                    )
                )
                tickets = result.scalars().all()
                if not tickets:
                    rules_triggered.append("sprint_goal_no_tickets")
                    evidence.append({
                        "type": "supporting",
                        "source": "kg",
                        "excerpt": f"Sprint goal '{intent.description[:50]}' has no linked tickets and 0 tickets found in workspace",
                    })
        
        # Rule: Linked items all closed but intent still active
        if intent.linked_entity_ids:
            result = await db.execute(
                select(Entity).where(
                    Entity.workspace_id == self.workspace_id,
                    Entity.id.in_(intent.linked_entity_ids),
                    Entity.valid_to == None,
                )
            )
            linked = result.scalars().all()
            
            closed_states = ("closed", "merged", "done", "cancelled")
            all_closed = all(e.attributes.get("state") in closed_states for e in linked) if linked else False
            
            if all_closed and linked:
                rules_triggered.append("all_items_closed_intent_open")
                evidence.append({
                    "type": "supporting",
                    "source": "kg",
                    "excerpt": f"All {len(linked)} linked items are closed but intent remains active",
                })
        
        if rules_triggered:
            confidence = min(0.95, 0.7 + len(rules_triggered) * 0.1)
            severity = "high" if len(rules_triggered) > 1 else "medium"
            
            return {
                "is_drift": True,
                "confidence": confidence,
                "severity": severity,
                "description": f"Rule-based drift: {', '.join(rules_triggered)}",
                "expected_state": intent.description,
                "observed_state": f"Triggers: {', '.join(rules_triggered)}",
                "evidence": evidence,
                "reasoning_trace": f"Rule-based check triggered {len(rules_triggered)} rules: {rules_triggered}",
            }
        
        return None
    
    async def _evidence_based_check(self, intent: Intent, db: AsyncSession) -> Optional[Dict[str, Any]]:
        """Layer 2: Evidence-based drift detection.
        
        Gathers evidence from the knowledge graph and checks for semantic misalignment.
        """
        evidence = []
        
        # Gather linked entities
        linked_entities = []
        if intent.linked_entity_ids:
            result = await db.execute(
                select(Entity).where(
                    Entity.workspace_id == self.workspace_id,
                    Entity.id.in_(intent.linked_entity_ids),
                    Entity.valid_to == None,
                )
            )
            linked_entities = result.scalars().all()
        
        # Gather recent events related to intent keywords
        intent_keywords = intent.description.lower().split()[:10]
        keyword_filter = "|".join(intent_keywords)
        
        result = await db.execute(
            select(Event).where(
                Event.workspace_id == self.workspace_id,
                Event.event_timestamp >= datetime.utcnow() - timedelta(days=7),
            ).order_by(Event.event_timestamp.desc()).limit(20)
        )
        recent_events = result.scalars().all()
        
        # Build evidence
        for entity in linked_entities:
            evidence.append({
                "type": "supporting" if entity.attributes.get("state") in ("open", "in_progress") else "contradicting",
                "source": entity.source_system,
                "url": entity.url,
                "excerpt": f"{entity.name} ({entity.attributes.get('state', 'unknown')})",
            })
        
        # Simple heuristic: if intent mentions specific keywords not found in recent activity
        if intent.requirements:
            req_keywords = " ".join(intent.requirements).lower()
            matching_events = [
                e for e in recent_events
                if e.title and any(req in e.title.lower() for req in intent.requirements)
            ]
            
            if not matching_events and len(intent.requirements) > 0:
                evidence.append({
                    "type": "contradicting",
                    "source": "events",
                    "excerpt": f"No recent activity matching requirements: {intent.requirements[:3]}",
                })
                
                return {
                    "is_drift": True,
                    "confidence": 0.75,
                    "severity": "medium",
                    "description": f"No recent activity matches intent requirements: {intent.description[:80]}",
                    "expected_state": intent.description,
                    "observed_state": "No matching activity in last 7 days",
                    "evidence": evidence,
                    "reasoning_trace": "Evidence-based: requirements not found in recent events",
                }
        
        return None
    
    async def _llm_based_check(self, intent: Intent, db: AsyncSession) -> Optional[Dict[str, Any]]:
        """Layer 3: LLM-based deep drift detection.
        
        Uses the LLM to compare intent description with observed state from KG.
        Only run for high-priority intents to manage costs.
        """
        # Gather context
        result = await db.execute(
            select(Entity).where(
                Entity.workspace_id == self.workspace_id,
                Entity.id.in_(intent.linked_entity_ids or []),
                Entity.valid_to == None,
            )
        )
        linked = result.scalars().all()
        
        observed_parts = []
        for entity in linked:
            observed_parts.append(f"- {entity.entity_type}: {entity.name} (state: {entity.attributes.get('state', 'unknown')})")
        
        if not observed_parts:
            # No linked entities, check for any related activity
            result = await db.execute(
                select(Event).where(
                    Event.workspace_id == self.workspace_id,
                    Event.event_timestamp >= datetime.utcnow() - timedelta(days=3),
                ).order_by(Event.event_timestamp.desc()).limit(10)
            )
            recent = result.scalars().all()
            for e in recent:
                observed_parts.append(f"- {e.action} {e.object_type}: {e.title}")
        
        observed_state = "\n".join(observed_parts) if observed_parts else "No activity observed"
        
        evidence = [
            {"type": "supporting", "source": "intent", "excerpt": intent.description},
            {"type": "supporting", "source": "kg", "excerpt": observed_state[:500]},
        ]
        
        # Call LLM
        result = await detect_drift_with_llm(
            intent_description=intent.description,
            observed_state=observed_state,
            evidence=evidence,
        )
        
        if result["is_drift"] and result["confidence"] >= self.confidence_threshold:
            return {
                "is_drift": True,
                "confidence": result["confidence"],
                "severity": result.get("severity", "medium"),
                "description": result["description"],
                "expected_state": intent.description,
                "observed_state": observed_state,
                "evidence": evidence,
                "reasoning_trace": f"LLM-based detection with confidence {result['confidence']}",
            }
        
        return None
    
    async def _create_drift_detection(
        self,
        intent: Intent,
        drift_data: Dict[str, Any],
        detection_method: str,
        db: AsyncSession,
    ) -> DriftDetection:
        """Create a drift detection record and optionally an action."""
        drift = DriftDetection(
            workspace_id=self.workspace_id,
            intent_id=intent.id,
            drift_type=self._classify_drift_type(drift_data),
            severity=drift_data["severity"],
            expected_state=drift_data["expected_state"],
            observed_state=drift_data["observed_state"],
            drift_description=drift_data["description"],
            evidence=drift_data.get("evidence", []),
            reasoning_trace=drift_data.get("reasoning_trace", ""),
            confidence=drift_data["confidence"],
            detection_method=detection_method,
            status="detected",
            trigger_type="scheduled",
        )
        db.add(drift)
        await db.flush()  # Get drift ID
        
        # Create action for high/critical severity
        if drift.severity in ("critical", "high"):
            action = Action(
                workspace_id=self.workspace_id,
                drift_detection_id=drift.id,
                action_type="alert_slack",
                action_level="read",
                approval_required="one_by_one",
                title=f"🔍 Drift Detected: {drift.drift_description[:80]}",
                description=self._format_alert_description(drift),
                status="draft",
                reasoning_summary=drift.reasoning_trace,
            )
            db.add(action)
            
            logger.info(f"Created action for drift {drift.id}: {drift.drift_description[:80]}")
        
        return drift
    
    def _classify_drift_type(self, drift_data: Dict[str, Any]) -> str:
        """Classify the type of drift."""
        description = drift_data.get("description", "").lower()
        
        if "deadline" in description or "passed" in description:
            return "velocity_drop"
        elif "closed" in description and "open" in description:
            return "stale_priority"
        elif "no" in description and ("ticket" in description or "activity" in description):
            return "missing_requirements"
        elif "implement" in description or "spec" in description:
            return "implementation_mismatch"
        else:
            return "scope_creep"
    
    def _format_alert_description(self, drift: DriftDetection) -> str:
        """Format a drift alert for human consumption."""
        parts = [
            f"*Drift Type:* {drift.drift_type}",
            f"*Severity:* {drift.severity}",
            f"*Confidence:* {drift.confidence:.0%}",
            f"",
            f"*Expected:* {drift.expected_state[:200]}",
            f"",
            f"*Observed:* {drift.observed_state[:200]}",
        ]
        
        if drift.evidence:
            parts.extend(["", "*Evidence:*"])
            for e in drift.evidence[:3]:
                parts.append(f"• [{e.get('type', '?')}] {e.get('excerpt', '')[:100]}")
        
        parts.extend(["", f"*Method:* {drift.detection_method}"])
        
        return "\n".join(parts)


# Import here to avoid circular
from datetime import timedelta


async def run_scheduled_drift_checks():
    """Entry point for scheduled drift checks across all workspaces."""
    async with AsyncSessionLocal() as db:
        from app.models.workspace import Workspace
        
        result = await db.execute(select(Workspace).where(Workspace.status == "active"))
        workspaces = result.scalars().all()
        
        for ws in workspaces:
            try:
                engine = ReasoningEngine(ws.id)
                await engine.run_scheduled_check()
            except Exception as e:
                logger.error(f"Error in drift check for workspace {ws.id}: {e}", exc_info=True)
