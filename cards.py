"""Block Kit builders for prospect cards — pure functions, no side effects."""
from __future__ import annotations


def prospect_card(
    prospect_id: int,
    contact_name: str,
    title: str,
    company: str,
    intent_signals: str,
    suggested_angle: str,
    last_activity: str,
    linkedin_url: str = "",
    location: str = "",
) -> list[dict]:
    """Build an interactive prospect card with draft + disposition buttons."""
    name_display = f"<{linkedin_url}|{contact_name}>" if linkedin_url else contact_name
    linkedin_field = f"<{linkedin_url}|View Profile>" if linkedin_url else "_Not available_"

    return [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": f"🎯 {contact_name}", "emoji": True},
        },
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Title:* {title or '—'}"},
                {"type": "mrkdwn", "text": f"*Company:* {company or '—'}"},
                {"type": "mrkdwn", "text": f"*Location:* 📍 {location or 'Unknown'}"},
                {"type": "mrkdwn", "text": f"*LinkedIn:* {linkedin_field}"},
            ],
        },
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Intent:* {intent_signals or 'No signals yet'}"},
                {"type": "mrkdwn", "text": f"*Last activity:* {last_activity or 'No touchpoints'}"},
            ],
        },
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": f"💡 *Suggested angle:* {suggested_angle or 'Research needed'}"},
        },
        {
            "type": "actions",
            "block_id": f"draft_{prospect_id}",
            "elements": [
                _button("✍️ Draft Email", "prospect_draft_email", prospect_id),
                _button("💬 Draft LinkedIn", "prospect_draft_linkedin", prospect_id),
                _button("📩 Draft InMail", "prospect_draft_inmail", prospect_id),
            ],
        },
        {
            "type": "actions",
            "block_id": f"disposition_{prospect_id}",
            "elements": [
                _button("✅ Accept", "prospect_accept", prospect_id, style="primary"),
                _button("⏭️ Skip", "prospect_skip", prospect_id),
                _button("❌ Ignore", "prospect_ignore", prospect_id, style="danger"),
            ],
        },
        {"type": "divider"},
    ]


def resolved_card(
    contact_name: str,
    title: str,
    company: str,
    status: str,
) -> list[dict]:
    """A prospect card after the user has acted — no buttons, status badge only."""
    emoji = {"accepted": "✅", "skipped": "⏭️", "ignored": "❌"}.get(status, "❓")
    return [
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"{emoji} ~{contact_name}~ — {title} @ {company} — *{status}*",
            },
        },
        {"type": "divider"},
    ]


def prospect_batch_header(count: int) -> list[dict]:
    return [
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"📋 *Here are {count} prospects for you to review.*\nDraft a message, accept, skip, or ignore each one.",
            },
        },
        {"type": "divider"},
    ]


def draft_result_blocks(
    contact_name: str,
    channel: str,
    draft_text: str,
    prospect_id: int,
    action_id: int = 0,
    base_url: str = "",
) -> list[dict]:
    """Blocks shown after a draft is generated, with open-in-app buttons."""
    channel_label = {"email": "✉️ Email", "linkedin": "💬 LinkedIn", "inmail": "📩 InMail"}.get(channel, channel)

    blocks: list[dict] = [
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"{channel_label} *Draft for {contact_name}*\n\n```{draft_text}```",
            },
        },
    ]

    # Build action buttons row
    buttons: list[dict] = []

    # "Open in Gmail" / "Open LinkedIn" link button (if we have a web URL)
    if base_url and action_id:
        if channel == "email":
            buttons.append({
                "type": "button",
                "text": {"type": "plain_text", "text": "📧 Open in Gmail", "emoji": True},
                "url": f"{base_url}/draft/{action_id}",
            })
        elif channel in ("linkedin", "inmail"):
            buttons.append({
                "type": "button",
                "text": {"type": "plain_text", "text": "🔗 Open LinkedIn", "emoji": True},
                "url": f"{base_url}/linkedin/{prospect_id}",
            })

    # Regenerate button
    buttons.append({
        "type": "button",
        "text": {"type": "plain_text", "text": "🔄 Regenerate", "emoji": True},
        "action_id": f"regenerate_{channel}",
        "value": str(prospect_id),
    })

    blocks.append({"type": "actions", "elements": buttons})
    return blocks


# ── helpers ─────────────────────────────────────────────────────────────────

def _button(text: str, action_id: str, prospect_id: int, style: str | None = None) -> dict:
    btn: dict = {
        "type": "button",
        "text": {"type": "plain_text", "text": text, "emoji": True},
        "action_id": action_id,
        "value": str(prospect_id),
    }
    if style:
        btn["style"] = style
    return btn
