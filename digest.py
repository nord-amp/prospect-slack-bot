"""Daily contact digest — both on-demand and scheduled."""
from outreach_client import get_contacts_to_follow_up
from claude_client import digest_summary
import db


def build_digest(user_id: str, owner_id: str | None = None) -> str:
    """Return a formatted Slack mrkdwn digest string for a single user."""
    contacts = get_contacts_to_follow_up(owner_id=owner_id, limit=5)

    if not contacts:
        return "✅ You're all caught up — no overdue contacts right now."

    # Log that these contacts were surfaced
    for c in contacts[:3]:
        db.log_nudge(
            user_id=user_id,
            contact=c["name"],
            company=c["company"],
            nudge_type="daily_digest",
            message="Surfaced in daily digest",
        )

    summary = digest_summary(contacts)
    bullets = "\n".join(
        f"• *{c['name']}* — {c['title']} @ {c['company']}" for c in contacts
    )

    return (
        f"📋 *Your Daily SDR Digest*\n\n"
        f"{summary}\n\n"
        f"*Contacts to hit today:*\n{bullets}\n\n"
        f"_Use `/draft [name]` to generate a personalised message for any of these._"
    )


def run_scheduled_digest(app, channel_id: str) -> None:
    """Called by APScheduler — posts digest to the team channel."""
    contacts = get_contacts_to_follow_up(limit=5)
    if not contacts:
        return

    summary = digest_summary(contacts)
    bullets = "\n".join(
        f"• *{c['name']}* — {c['title']} @ {c['company']}" for c in contacts
    )

    try:
        app.client.chat_postMessage(
            channel=channel_id,
            text="📋 Daily SDR Digest",
            blocks=[
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": f"📋 *Daily SDR Digest*\n\n{summary}"},
                },
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": f"*Contacts to hit today:*\n{bullets}"},
                },
                {
                    "type": "context",
                    "elements": [
                        {"type": "mrkdwn", "text": "Use `/draft [name]` to generate a personalised message"}
                    ],
                },
            ],
        )
    except Exception as exc:
        print(f"[digest] Failed to post scheduled digest: {exc}")
