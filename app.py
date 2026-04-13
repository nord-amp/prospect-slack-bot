"""SDR Slack Bot — entry point.

Commands:
  /digest          — your personalised contact digest right now
  /draft [name] [context]  — generate a cold outreach email
  /nudges          — show your recent nudge log

Scheduled:
  Daily digest posted to SDR_CHANNEL_ID at DIGEST_HOUR (default 9am)
"""
import logging
from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler
from apscheduler.schedulers.background import BackgroundScheduler

import config
import db
from digest import build_digest, run_scheduled_digest
from draft import build_draft
from nudges import send_nudges

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

app = App(token=config.SLACK_BOT_TOKEN)


# ── /digest ─────────────────────────────────────────────────────────────────

@app.command("/digest")
def cmd_digest(ack, body, client):
    ack()
    user_id = body["user_id"]
    channel_id = body["channel_id"]

    client.chat_postEphemeral(channel=channel_id, user=user_id, text="🔄 Building your digest…")

    text = build_digest(user_id=user_id)
    client.chat_postEphemeral(channel=channel_id, user=user_id, text=text)


# ── /draft ───────────────────────────────────────────────────────────────────

@app.command("/draft")
def cmd_draft(ack, body, client):
    ack()
    user_id = body["user_id"]
    channel_id = body["channel_id"]
    text = (body.get("text") or "").strip()

    if not text:
        client.chat_postEphemeral(
            channel=channel_id,
            user=user_id,
            text=(
                "Usage: `/draft [contact name] [optional context]`\n"
                "Example: `/draft Sarah Chen following up after our demo last week`"
            ),
        )
        return

    # First two words treated as name; remainder as context
    parts = text.split(None, 2)
    name = f"{parts[0]} {parts[1]}" if len(parts) >= 2 else parts[0]
    context = parts[2] if len(parts) > 2 else ""

    client.chat_postEphemeral(channel=channel_id, user=user_id, text=f"✍️ Drafting for *{name}*…")

    draft = build_draft(name, context)

    client.chat_postEphemeral(
        channel=channel_id,
        user=user_id,
        blocks=[
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"✉️ *Draft for {name}*\n\n```{draft}```",
                },
            },
            {
                "type": "actions",
                "elements": [
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "🔄 Regenerate"},
                        "action_id": "regenerate_draft",
                        "value": f"{name}|||{context}",
                    },
                ],
            },
        ],
    )


# ── /nudges ──────────────────────────────────────────────────────────────────

@app.command("/nudges")
def cmd_nudges(ack, body, client):
    ack()
    user_id = body["user_id"]
    channel_id = body["channel_id"]

    rows = db.get_history(user_id, limit=10)

    if not rows:
        client.chat_postEphemeral(channel=channel_id, user=user_id, text="No nudge history yet. 🎯")
        return

    lines = []
    for (nid, contact, company, nudge_type, message, sent_at, acked) in rows:
        icon = "✅" if acked else "🔔"
        lines.append(f"{icon} *{contact}* @ {company} — _{nudge_type}_ ({sent_at[:10]})\n> {message}")

    client.chat_postEphemeral(
        channel=channel_id,
        user=user_id,
        text="📋 *Your Nudge Log*\n\n" + "\n\n".join(lines),
    )


# ── Button actions ────────────────────────────────────────────────────────────

@app.action("ack_nudge")
def action_ack_nudge(ack, body, client):
    ack()
    nudge_id = int(body["actions"][0]["value"])
    db.acknowledge(nudge_id)
    client.chat_postEphemeral(
        channel=body["channel"]["id"],
        user=body["user"]["id"],
        text="✅ Nudge marked as done.",
    )


@app.action("draft_from_nudge")
def action_draft_from_nudge(ack, body, client):
    ack()
    name = body["actions"][0]["value"]
    draft = build_draft(name)
    client.chat_postEphemeral(
        channel=body["channel"]["id"],
        user=body["user"]["id"],
        text=f"✉️ *Draft for {name}*\n\n```{draft}```",
    )


@app.action("regenerate_draft")
def action_regenerate(ack, body, client):
    ack()
    value = body["actions"][0]["value"]
    name, _, context = value.partition("|||")
    draft = build_draft(name.strip(), context.strip())
    client.chat_postEphemeral(
        channel=body["channel"]["id"],
        user=body["user"]["id"],
        text=f"🔄 *Regenerated draft for {name}*\n\n```{draft}```",
    )


# ── Scheduler ─────────────────────────────────────────────────────────────────

def _start_scheduler() -> BackgroundScheduler:
    scheduler = BackgroundScheduler()

    if config.SDR_CHANNEL_ID:
        scheduler.add_job(
            run_scheduled_digest,
            "cron",
            hour=config.DIGEST_HOUR,
            minute=0,
            args=[app, config.SDR_CHANNEL_ID],
            id="daily_digest",
            replace_existing=True,
        )
        logging.info(f"Daily digest scheduled at {config.DIGEST_HOUR}:00 → {config.SDR_CHANNEL_ID}")
    else:
        logging.warning("SDR_CHANNEL_ID not set — scheduled digest disabled")

    scheduler.start()
    return scheduler


# ── Main ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    db.init_db()
    scheduler = _start_scheduler()

    logging.info("⚡ SDR Bot starting…")
    SocketModeHandler(app, config.SLACK_APP_TOKEN).start()
