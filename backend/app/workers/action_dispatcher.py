"""Action Dispatcher — sends alerts and handles human-in-the-loop approvals.

Currently supports Slack as the primary UI. Actions are dispatched as Slack
messages with interactive buttons for Approve/Reject/Modify."""

import logging
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.action import Action
from app.models.drift import DriftDetection

logger = logging.getLogger(__name__)


async def dispatch_pending_actions():
    """Find and dispatch pending actions (Slack alerts)."""
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Action).where(
                Action.status == "draft",
                Action.action_type == "alert_slack",
            )
        )
        actions = result.scalars().all()
        
        for action in actions:
            try:
                await dispatch_slack_alert(action, db)
            except Exception as e:
                logger.error(f"Error dispatching action {action.id}: {e}", exc_info=True)
                action.status = "error"
                await db.commit()


async def dispatch_slack_alert(action: Action, db: AsyncSession):
    """Send a drift alert to Slack with interactive buttons.
    
    Uses Block Kit for rich formatting with Approve/Reject/Modify buttons.
    """
    if not settings.SLACK_BOT_TOKEN:
        logger.warning("No Slack bot token configured, logging alert instead")
        action.status = "sent"  # Mark as sent for demo
        action.slack_channel = "#demo-channel"
        await db.commit()
        return
    
    import httpx
    
    channel = action.slack_channel or "#engineering"
    
    # Build Block Kit message
    drift = action.drift_detection
    severity_emoji = {
        "critical": "🚨",
        "high": "⚠️",
        "medium": "ℹ️",
        "low": "💡",
    }.get(drift.severity, "ℹ️") if drift else "ℹ️"
    
    blocks = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": f"{severity_emoji} Drift Alert: {action.title[:100]}",
            },
        },
        {
            "type": "section",
            "fields": [
                {
                    "type": "mrkdwn",
                    "text": f"*Severity:*\n{drift.severity.upper() if drift else 'UNKNOWN'}",
                },
                {
                    "type": "mrkdwn",
                    "text": f"*Confidence:*\n{drift.confidence:.0% if drift else 'N/A'}",
                },
                {
                    "type": "mrkdwn",
                    "text": f"*Method:*\n{drift.detection_method if drift else 'unknown'}",
                },
                {
                    "type": "mrkdwn",
                    "text": f"*Type:*\n{drift.drift_type if drift else 'unknown'}",
                },
            ],
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": action.description[:3000] if action.description else "No details available",
            },
        },
    ]
    
    # Add evidence if available
    if drift and drift.evidence:
        evidence_text = "\n".join([
            f"• *{e.get('type', '').upper()}*: {e.get('excerpt', '')[:100]}"
            for e in drift.evidence[:3]
        ])
        if evidence_text:
            blocks.append({
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*Evidence:*\n{evidence_text}",
                },
            })
    
    # Add action buttons
    blocks.append({
        "type": "actions",
        "elements": [
            {
                "type": "button",
                "text": {
                    "type": "plain_text",
                    "text": "✅ Acknowledge",
                },
                "style": "primary",
                "action_id": f"drift_{drift.id}_approve" if drift else "drift_unknown_approve",
                "value": "acknowledge",
            },
            {
                "type": "button",
                "text": {
                    "type": "plain_text",
                    "text": "❌ Dismiss",
                },
                "style": "danger",
                "action_id": f"drift_{drift.id}_reject" if drift else "drift_unknown_reject",
                "value": "dismiss",
            },
            {
                "type": "button",
                "text": {
                    "type": "plain_text",
                    "text": "📝 View Details",
                },
                "action_id": f"drift_{drift.id}_details" if drift else "drift_unknown_details",
                "url": f"http://localhost:3000/drifts/{drift.id if drift else 'unknown'}",
            },
        ],
    })
    
    # Send to Slack
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                "https://slack.com/api/chat.postMessage",
                headers={
                    "Authorization": f"Bearer {settings.SLACK_BOT_TOKEN}",
                    "Content-Type": "application/json",
                },
                json={
                    "channel": channel,
                    "text": f"Drift Alert: {action.title}",  # Fallback text
                    "blocks": blocks,
                },
                timeout=10.0,
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get("ok"):
                    action.status = "sent"
                    action.slack_channel = channel
                    action.slack_message_ts = data.get("ts")
                    action.executed_at = datetime.utcnow()
                    logger.info(f"Slack alert sent for action {action.id}")
                else:
                    logger.error(f"Slack API error: {data.get('error')}")
                    action.status = "error"
            else:
                logger.error(f"Slack HTTP error: {response.status_code}")
                action.status = "error"
        
        await db.commit()
        
    except Exception as e:
        logger.error(f"Error sending Slack alert: {e}")
        action.status = "error"
        await db.commit()


async def send_slack_message(channel: str, text: str, blocks: Optional[list] = None):
    """Send a simple Slack message."""
    if not settings.SLACK_BOT_TOKEN:
        logger.info(f"[SLACK MOCK] To {channel}: {text}")
        return
    
    import httpx
    
    try:
        async with httpx.AsyncClient() as client:
            payload = {
                "channel": channel,
                "text": text,
            }
            if blocks:
                payload["blocks"] = blocks
            
            await client.post(
                "https://slack.com/api/chat.postMessage",
                headers={
                    "Authorization": f"Bearer {settings.SLACK_BOT_TOKEN}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=10.0,
            )
    except Exception as e:
        logger.error(f"Error sending Slack message: {e}")
