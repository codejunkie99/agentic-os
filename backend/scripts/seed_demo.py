"""Seed demo data for local development and UI testing.

Run with: python -m backend.scripts.seed_demo <workspace_id>
Or via API: POST /api/v1/workspaces/{id}/seed
"""

import asyncio
import sys
import uuid
from datetime import datetime, timedelta

sys.path.insert(0, ".")

from app.core.database import AsyncSessionLocal, init_db
from app.models.event import Event
from app.models.entity import Entity, Relationship, EntityEmbedding
from app.models.intent import Intent, IntentSource
from app.models.drift import DriftDetection
from app.models.action import Action


async def seed_workspace(workspace_id: str):
    """Seed a workspace with demo data."""
    ws_id = uuid.UUID(workspace_id)
    
    async with AsyncSessionLocal() as db:
        print(f"🌱 Seeding workspace {workspace_id}...")
        
        # 1. Create sample events
        events_data = [
            # Sprint goal created
            {
                "actor_id": "sarah@acme.com",
                "action": "created",
                "object_type": "sprint",
                "object_id": "cycle_001",
                "source_system": "linear",
                "title": "Sprint 23: Auth Refactor & Onboarding Flow",
                "body": "Goal: Improve authentication reliability and simplify onboarding.\n\n- Implement JWT-based auth with refresh tokens\n- Fix OAuth redirect loop on mobile browsers\n- Build onboarding wizard for new team invites\n- Update API documentation for auth endpoints",
                "url": "https://linear.app/acme/cycle/001",
            },
            # Tickets created
            {"actor_id": "alex@acme.com", "action": "created", "object_type": "ticket", "object_id": "ENG-234", "source_system": "linear", "title": "Implement JWT token generation with RS256", "body": "Generate JWT access tokens using RS256 algorithm. Include claims for user_id, team_id, and scopes.", "url": "https://linear.app/acme/issue/ENG-234"},
            {"actor_id": "maya@acme.com", "action": "created", "object_type": "ticket", "object_id": "ENG-235", "source_system": "linear", "title": "Build refresh token rotation flow", "body": "Implement refresh token rotation with automatic revocation of previous tokens on use.", "url": "https://linear.app/acme/issue/ENG-235"},
            {"actor_id": "alex@acme.com", "action": "created", "object_type": "ticket", "object_id": "ENG-236", "source_system": "linear", "title": "Fix OAuth redirect loop on Safari iOS", "body": "Users on Safari iOS are experiencing infinite redirect loops during OAuth callback. Need to investigate state parameter handling.", "url": "https://linear.app/acme/issue/ENG-236"},
            {"actor_id": "jordan@acme.com", "action": "created", "object_type": "ticket", "object_id": "ENG-237", "source_system": "linear", "title": "Create onboarding wizard UI", "body": "Design and implement 3-step onboarding wizard for new team member invitations.", "url": "https://linear.app/acme/issue/ENG-237"},
            {"actor_id": "maya@acme.com", "action": "created", "object_type": "ticket", "object_id": "ENG-238", "source_system": "linear", "title": "Update auth API documentation", "body": "Refresh OpenAPI spec with new JWT endpoints and authentication flows.", "url": "https://linear.app/acme/issue/ENG-238"},
            # PRs (some matching tickets, some NOT matching — this creates drift)
            {"actor_id": "alex@acme.com", "action": "created", "object_type": "pull_request", "object_id": "gh_pr_456", "source_system": "github", "title": "feat: Implement session-based authentication", "body": "This PR implements session-based authentication using server-side sessions stored in Redis.\n\nCloses ENG-234\n\nNote: Using sessions instead of JWT as discussed in #backend-discussion. JWT added unnecessary complexity for our use case.", "url": "https://github.com/acme/api/pull/456"},
            {"actor_id": "maya@acme.com", "action": "created", "object_type": "pull_request", "object_id": "gh_pr_457", "source_system": "github", "title": "feat: Add refresh token rotation", "body": "Implements refresh token rotation with automatic revocation. Includes tests for edge cases.\n\nFixes ENG-235", "url": "https://github.com/acme/api/pull/457"},
            {"actor_id": "alex@acme.com", "action": "created", "object_type": "pull_request", "object_id": "gh_pr_458", "source_system": "github", "title": "fix: Safari OAuth redirect loop", "body": "Fixes the infinite redirect loop on Safari iOS by properly validating state parameter and adding SameSite cookie attribute.\n\nFixes ENG-236", "url": "https://github.com/acme/api/pull/458"},
            # A PR that does NOT match the sprint goal (creates drift!)
            {"actor_id": "jordan@acme.com", "action": "created", "object_type": "pull_request", "object_id": "gh_pr_459", "source_system": "github", "title": "feat: Add dark mode toggle to dashboard", "body": "Adds a dark mode toggle to the main dashboard. Includes theme persistence in localStorage and system preference detection.\n\nThis was a quick Friday afternoon project — hope it's useful!", "url": "https://github.com/acme/web/pull/459"},
            # Slack messages
            {"actor_id": "alex@acme.com", "action": "created", "object_type": "message", "object_id": "slack_msg_001", "source_system": "slack", "title": "Going with session auth instead of JWT", "body": "After discussing with @maya, we decided session-based auth is simpler and fits our architecture better. The JWT PR is still open but we'll close it in favor of #456. Let me know if concerns!", "url": None},
            {"actor_id": "sarah@acme.com", "action": "created", "object_type": "message", "object_id": "slack_msg_002", "source_system": "slack", "title": "Sprint check-in: we're 3 days in", "body": "Quick check-in — looks like ENG-234 (JWT) is being replaced with session auth. Is this aligned with the sprint goal? The spec says JWT specifically. Let's discuss in standup.", "url": None},
        ]
        
        for i, ed in enumerate(events_data):
            event = Event(
                workspace_id=ws_id,
                actor_id=ed["actor_id"],
                actor_type="user",
                action=ed["action"],
                object_type=ed["object_type"],
                object_id=ed["object_id"],
                source_system=ed["source_system"],
                source_event_id=f"demo_{i}",
                title=ed["title"],
                body=ed["body"],
                url=ed["url"],
                event_timestamp=datetime.utcnow() - timedelta(hours=len(events_data) - i),
                processed=True,
            )
            db.add(event)
        
        await db.flush()
        print(f"  ✓ Created {len(events_data)} events")
        
        # 2. Create entities from events
        person_emails = ["alex@acme.com", "maya@acme.com", "jordan@acme.com", "sarah@acme.com"]
        persons = {}
        for email in person_emails:
            p = Entity(
                workspace_id=ws_id,
                entity_type="person",
                source_system="linear",
                source_id=email,
                name=email.split("@")[0].capitalize(),
                valid_from=datetime.utcnow(),
                attributes={"email": email, "role": "engineer"},
                confidence=1.0,
            )
            db.add(p)
            persons[email] = p
        
        # Sprint goal entity
        sprint = Entity(
            workspace_id=ws_id,
            entity_type="sprint_goal",
            source_system="linear",
            source_id="cycle_001",
            name="Sprint 23: Auth Refactor & Onboarding Flow",
            description="Improve authentication reliability and simplify onboarding",
            url="https://linear.app/acme/cycle/001",
            valid_from=datetime.utcnow(),
            attributes={"deadline": (datetime.utcnow() + timedelta(days=10)).isoformat(), "status": "active"},
            confidence=1.0,
        )
        db.add(sprint)
        
        # Ticket entities
        tickets = {
            "ENG-234": Entity(workspace_id=ws_id, entity_type="ticket", source_system="linear", source_id="ENG-234", name="Implement JWT token generation with RS256", description="Generate JWT access tokens using RS256 algorithm", url="https://linear.app/acme/issue/ENG-234", valid_from=datetime.utcnow(), attributes={"state": "open", "priority": "high"}, confidence=1.0),
            "ENG-235": Entity(workspace_id=ws_id, entity_type="ticket", source_system="linear", source_id="ENG-235", name="Build refresh token rotation flow", description="Implement refresh token rotation", url="https://linear.app/acme/issue/ENG-235", valid_from=datetime.utcnow(), attributes={"state": "in_progress", "priority": "high"}, confidence=1.0),
            "ENG-236": Entity(workspace_id=ws_id, entity_type="ticket", source_system="linear", source_id="ENG-236", name="Fix OAuth redirect loop on Safari iOS", description="Fix infinite redirect loops", url="https://linear.app/acme/issue/ENG-236", valid_from=datetime.utcnow(), attributes={"state": "open", "priority": "medium"}, confidence=1.0),
            "ENG-237": Entity(workspace_id=ws_id, entity_type="ticket", source_system="linear", source_id="ENG-237", name="Create onboarding wizard UI", description="3-step onboarding wizard", url="https://linear.app/acme/issue/ENG-237", valid_from=datetime.utcnow(), attributes={"state": "open", "priority": "medium"}, confidence=1.0),
            "ENG-238": Entity(workspace_id=ws_id, entity_type="ticket", source_system="linear", source_id="ENG-238", name="Update auth API documentation", description="Refresh OpenAPI spec", url="https://linear.app/acme/issue/ENG-238", valid_from=datetime.utcnow(), attributes={"state": "open", "priority": "low"}, confidence=1.0),
        }
        for t in tickets.values():
            db.add(t)
        
        # PR entities
        prs = {
            "gh_pr_456": Entity(workspace_id=ws_id, entity_type="pull_request", source_system="github", source_id="gh_pr_456", name="feat: Implement session-based authentication", description="Implements session-based auth using Redis", url="https://github.com/acme/api/pull/456", valid_from=datetime.utcnow(), attributes={"state": "open", "additions": 450, "deletions": 120}, confidence=1.0),
            "gh_pr_457": Entity(workspace_id=ws_id, entity_type="pull_request", source_system="github", source_id="gh_pr_457", name="feat: Add refresh token rotation", description="Refresh token rotation with revocation", url="https://github.com/acme/api/pull/457", valid_from=datetime.utcnow(), attributes={"state": "open", "additions": 230, "deletions": 45}, confidence=1.0),
            "gh_pr_458": Entity(workspace_id=ws_id, entity_type="pull_request", source_system="github", source_id="gh_pr_458", name="fix: Safari OAuth redirect loop", description="Fix Safari redirect loop", url="https://github.com/acme/api/pull/458", valid_from=datetime.utcnow(), attributes={"state": "merged", "additions": 89, "deletions": 12}, confidence=1.0),
            "gh_pr_459": Entity(workspace_id=ws_id, entity_type="pull_request", source_system="github", source_id="gh_pr_459", name="feat: Add dark mode toggle to dashboard", description="Dark mode toggle (not in sprint scope!)", url="https://github.com/acme/web/pull/459", valid_from=datetime.utcnow(), attributes={"state": "open", "additions": 340, "deletions": 80}, confidence=1.0),
        }
        for p in prs.values():
            db.add(p)
        
        await db.flush()
        print(f"  ✓ Created {len(persons)} persons, {len(tickets)} tickets, {len(prs)} PRs, 1 sprint goal")
        
        # 3. Create relationships
        # Ticket -> Sprint (all tickets part of sprint)
        for ticket in tickets.values():
            db.add(Relationship(
                workspace_id=ws_id,
                source_entity_id=sprint.id,
                target_entity_id=ticket.id,
                relation_type="contains",
                extraction_method="system",
                confidence=1.0,
                evidence="Tickets created during sprint cycle",
            ))
        
        # PR -> Ticket (implements)
        db.add(Relationship(workspace_id=ws_id, source_entity_id=prs["gh_pr_456"].id, target_entity_id=tickets["ENG-234"].id, relation_type="implements", extraction_method="regex", confidence=0.9, evidence="PR body: 'Closes ENG-234'"))
        db.add(Relationship(workspace_id=ws_id, source_entity_id=prs["gh_pr_457"].id, target_entity_id=tickets["ENG-235"].id, relation_type="implements", extraction_method="regex", confidence=0.9, evidence="PR body: 'Fixes ENG-235'"))
        db.add(Relationship(workspace_id=ws_id, source_entity_id=prs["gh_pr_458"].id, target_entity_id=tickets["ENG-236"].id, relation_type="implements", extraction_method="regex", confidence=0.9, evidence="PR body: 'Fixes ENG-236'"))
        # PR 459 has NO linked ticket (scope creep!)
        
        # Person -> Entity (authored)
        db.add(Relationship(workspace_id=ws_id, source_entity_id=persons["alex@acme.com"].id, target_entity_id=prs["gh_pr_456"].id, relation_type="authored", extraction_method="system", confidence=1.0))
        db.add(Relationship(workspace_id=ws_id, source_entity_id=persons["maya@acme.com"].id, target_entity_id=prs["gh_pr_457"].id, relation_type="authored", extraction_method="system", confidence=1.0))
        db.add(Relationship(workspace_id=ws_id, source_entity_id=persons["jordan@acme.com"].id, target_entity_id=prs["gh_pr_459"].id, relation_type="authored", extraction_method="system", confidence=1.0))
        
        await db.flush()
        print("  ✓ Created relationships (ticket->sprint, PR->ticket, person->PR)")
        
        # 4. Create intent source + intent
        intent_source = IntentSource(
            workspace_id=ws_id,
            source_type="sprint_goal",
            source_system="linear",
            source_id="cycle_001",
            title="Sprint 23: Auth Refactor & Onboarding Flow",
            raw_text="Improve authentication reliability and simplify onboarding. Implement JWT-based auth with refresh tokens. Fix OAuth redirect loop. Build onboarding wizard. Update API docs.",
            parsed_intent={
                "requirements": [
                    "Implement JWT-based auth with RS256",
                    "Build refresh token rotation flow",
                    "Fix OAuth redirect loop on Safari iOS",
                    "Create onboarding wizard UI",
                    "Update auth API documentation",
                ],
                "success_criteria": ["All sprint items completed and reviewed"],
                "confidence": 0.85,
            },
            source_hash="abc123",
            hierarchy_level="team",
            valid_from=datetime.utcnow(),
        )
        db.add(intent_source)
        await db.flush()
        
        intent = Intent(
            workspace_id=ws_id,
            source_id=intent_source.id,
            intent_type="sprint_goal",
            description="Sprint 23: Auth Refactor & Onboarding Flow",
            requirements=[
                "Implement JWT-based auth with RS256",
                "Build refresh token rotation flow",
                "Fix OAuth redirect loop on Safari iOS",
                "Create onboarding wizard UI",
                "Update auth API documentation",
            ],
            success_criteria=["All sprint items completed and reviewed"],
            extraction_confidence=0.85,
            extraction_method="llm",
            status="active",
            priority="high",
            linked_entity_ids=[str(t.id) for t in tickets.values()],
            valid_from=datetime.utcnow(),
        )
        db.add(intent)
        await db.flush()
        print("  ✓ Created intent source and parsed intent")
        
        # 5. Create drift detections (the core feature!)
        drifts = [
            DriftDetection(
                workspace_id=ws_id,
                intent_id=intent.id,
                drift_type="implementation_mismatch",
                severity="high",
                expected_state="Sprint goal requires JWT-based authentication with RS256 algorithm (ENG-234)",
                observed_state="PR #456 implements session-based authentication instead of JWT. Slack discussion confirms this was an intentional change by alex@acme.com without updating the sprint goal or ticket.",
                drift_description="The sprint goal explicitly requires JWT-based auth, but PR #456 implements session-based auth. The team discussed this change in Slack but the sprint goal and ticket ENG-234 were never updated to reflect the new approach.",
                evidence=[
                    {"type": "supporting", "source": "linear", "excerpt": "Sprint 23: Auth Refactor — 'Implement JWT-based auth with refresh tokens'"},
                    {"type": "supporting", "source": "github", "url": "https://github.com/acme/api/pull/456", "excerpt": "feat: Implement session-based authentication — 'Using sessions instead of JWT as discussed in #backend-discussion'"},
                    {"type": "supporting", "source": "slack", "excerpt": "alex: 'Going with session auth instead of JWT. After discussing with @maya, session-based auth is simpler'"},
                    {"type": "contradicting", "source": "linear", "excerpt": "ENG-234 title: 'Implement JWT token generation with RS256' — ticket never updated"},
                ],
                reasoning_trace="Rule: PR #456 linked to ENG-234 but implements different approach than ticket requires. Slack shows team decided on sessions but sprint goal unchanged. Confidence: 0.92",
                confidence=0.92,
                detection_method="rule_based",
                status="detected",
                trigger_type="scheduled",
            ),
            DriftDetection(
                workspace_id=ws_id,
                intent_id=intent.id,
                drift_type="scope_creep",
                severity="medium",
                expected_state="Sprint scope: Auth refactor + onboarding (5 items)",
                observed_state="PR #459 'Add dark mode toggle to dashboard' is not linked to any sprint ticket and is not part of the sprint goal.",
                drift_description="PR #459 adds dark mode to the dashboard, which is not part of the current sprint goal. The PR was opened by jordan@acme.com as a 'quick Friday afternoon project' with no linked ticket or sprint alignment.",
                evidence=[
                    {"type": "supporting", "source": "github", "url": "https://github.com/acme/web/pull/459", "excerpt": "feat: Add dark mode toggle — 'This was a quick Friday afternoon project'"},
                    {"type": "supporting", "source": "linear", "excerpt": "Sprint 23 contains 5 items — none relate to dark mode or dashboard UI"},
                    {"type": "contradicting", "source": "github", "excerpt": "PR has no linked Linear ticket and no 'Fixes' reference"},
                ],
                reasoning_trace="Rule: PR #459 has no linked ticket and is not in sprint scope. Body text indicates it was ad-hoc work. Severity medium because it's not blocking but represents unplanned work.",
                confidence=0.88,
                detection_method="rule_based",
                status="detected",
                trigger_type="scheduled",
            ),
            DriftDetection(
                workspace_id=ws_id,
                intent_id=intent.id,
                drift_type="stale_priority",
                severity="low",
                expected_state="ENG-238 (API docs) should be addressed during auth refactor",
                observed_state="ENG-238 'Update auth API documentation' has no linked PR and shows no recent activity.",
                drift_description="Documentation ticket ENG-238 has been open for the entire sprint with no linked PR or commits. The team is focused on implementation but documentation is falling behind.",
                evidence=[
                    {"type": "supporting", "source": "linear", "excerpt": "ENG-238: state=open, no linked PR"},
                    {"type": "supporting", "source": "github", "excerpt": "No commits or PRs mentioning 'documentation' or 'ENG-238' in last 7 days"},
                ],
                reasoning_trace="Evidence-based: Documentation ticket has zero activity while implementation tickets have active PRs. Not a critical drift but risks shipping without docs.",
                confidence=0.72,
                detection_method="evidence_based",
                status="detected",
                trigger_type="scheduled",
            ),
        ]
        
        for d in drifts:
            db.add(d)
        await db.flush()
        print(f"  ✓ Created {len(drifts)} drift detections")
        
        # 6. Create actions (Slack alerts)
        for i, drift in enumerate(drifts):
            action = Action(
                workspace_id=ws_id,
                drift_detection_id=drift.id,
                action_type="alert_slack",
                action_level="read",
                approval_required="one_by_one",
                title=f"Drift Alert: {drift.drift_type}",
                description=f"{drift.drift_description[:300]}\n\nConfidence: {drift.confidence:.0%}",
                slack_channel="#engineering",
                status="draft",
                reasoning_summary=drift.reasoning_trace,
            )
            db.add(action)
        
        await db.commit()
        print("  ✓ Created actions (Slack alert drafts)")
        
        print(f"\n✅ Workspace {workspace_id} seeded successfully!")
        print(f"\n   Events: {len(events_data)}")
        print(f"   Entities: {len(persons)} persons, {len(tickets)} tickets, {len(prs)} PRs, 1 sprint")
        print(f"   Relationships: 13+")
        print(f"   Intents: 1 sprint goal")
        print(f"   Drift Detections: {len(drifts)} (2 high, 1 medium)")
        print(f"   Actions: {len(drifts)} (draft)")
        print(f"\n   🔑 Drift #1: JWT → Session auth switch (HIGH)")
        print(f"   🔑 Drift #2: Dark mode scope creep (MEDIUM)")
        print(f"   🔑 Drift #3: Documentation falling behind (LOW)")


async def main():
    if len(sys.argv) < 2:
        print("Usage: python -m backend.scripts.seed_demo <workspace_id>")
        print("\nFirst create a workspace:")
        print('  curl -X POST "http://localhost:8000/api/v1/workspaces/?name=Demo&slug=demo"')
        sys.exit(1)
    
    workspace_id = sys.argv[1]
    
    # Ensure DB is initialized
    await init_db()
    
    # Seed
    await seed_workspace(workspace_id)


if __name__ == "__main__":
    asyncio.run(main())
