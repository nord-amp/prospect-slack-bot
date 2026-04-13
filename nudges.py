"""Workflow nudges — generate, send, and log them."""
from outreach_client import get_contacts_to_follow_up
from claude_client import nudge_message
import db


def send_nudges(app, user_id: str, channel_id: str | None = None) -> None:
    """Check overdue contacts and post a nudge per contact to the user (or channel)."""
    contacts = get_contacts_to_follow_up(limit=5)
    target = channel_id or f"@{user_id}"

    for contact in contacts:
        nudge_type = "overdue_step" if contact.get("sequence_state") == "active" else "cold_contact"
        message = nudge_message(contact, nudge_type)

        nudge_id = db.log_nudge(
            user_id=user_id,
            contact=contact["name"],
            company=contact["company"],
            nudge_type=nudge_type,
            message=message,
        )

        try:
            app.client.chat_postMessage(
                channel=target,
                text=f"⏰ Nudge: {contact['name']}",
                blocks=[
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": (
                                f"⏰ *Workflow Nudge — {contact['name']}* "
                                f"({contact['title']} @ {contact['company']})\n\n{message}"
                            ),
                        },
                    },
                    {
                        "type": "actions",
                        "elements": [
                            {
                                "type": "button",
                                "text": {"type": "plain_text", "text": "✍️ Draft Reply"},
                                "action_id": "draft_from_nudge",
                                "value": contact["name"],
                            },
                            {
                                "type": "button",
                                "text": {"type": "plain_text", "text": "✓ Done"},
                                "action_id": "ack_nudge",
                                "style": "primary",
                                "value": str(nudge_id),
                            },
                        ],
                    },
                ],
            )
        except Exception as exc:
            print(f"[nudges] Failed to post nudge for {contact['name']}: {exc}")
