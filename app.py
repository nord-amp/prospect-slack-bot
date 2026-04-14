"""SDR Prospect Bot — Slack entry point.

Commands:
  /prospects       — get a batch of enriched prospect cards
  /draft [name] [channel] [context]  — draft email/linkedin/inmail
  /history         — view your prospect activity log
  /stats           — weekly activity summary
  /digest          — legacy daily digest
  /nudges          — legacy nudge log

All responses are sent as DMs to the user who triggered the command.

Scheduled:
  Daily digest → SDR_CHANNEL_ID at DIGEST_HOUR
"""
import logging

from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler
from apscheduler.schedulers.background import BackgroundScheduler

import config
import db
import cards
from prospects import surface_prospects, persist_and_build_blocks, rebuild_message_blocks
from draft import build_draft, build_draft_from_prospect
from history import build_history
from stats import build_stats
from digest import build_digest, run_scheduled_digest
from user_mapping import get_sf_user_id

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

app = App(token=config.SLACK_BOT_TOKEN)


# ── Helper: always DM the user ─────────────────────────────────────────────

def _dm(client, user_id: str) -> str:
    """Open (or reuse) a DM channel with the user and return its ID."""
    return client.conversations_open(users=[user_id])["channel"]["id"]


# ═══════════════════════════════════════════════════════════════════════════
#  COMMANDS
# ═══════════════════════════════════════════════════════════════════════════

@app.command("/prospects")
def cmd_prospects(ack, body, client):
    ack()
    user_id = body["user_id"]
    dm_channel = _dm(client, user_id)

    client.chat_postMessage(channel=dm_channel, text="🔄 Finding prospects and enriching data…")

    # Auto-detect which SDR this is in Salesforce
    sf_user_id = get_sf_user_id(client, user_id)
    prospects = surface_prospects(user_id, limit=5, sf_user_id=sf_user_id)

    if not prospects:
        client.chat_postMessage(channel=dm_channel, text="✅ No new prospects right now. Check back later!")
        return

    block_list, prospect_ids = persist_and_build_blocks(user_id, prospects)

    result = client.chat_postMessage(channel=dm_channel, text="📋 New prospects", blocks=block_list)
    message_ts = result["ts"]

    for pid in prospect_ids:
        db.set_prospect_message(pid, message_ts, dm_channel)


@app.command("/draft")
def cmd_draft(ack, body, client):
    ack()
    user_id = body["user_id"]
    dm_channel = _dm(client, user_id)
    text = (body.get("text") or "").strip()

    if not text:
        client.chat_postMessage(
            channel=dm_channel,
            text="Usage: `/draft [name] [email|linkedin|inmail] [context]`\n"
                 "Example: `/draft Sarah Chen email following up after our demo`",
        )
        return

    parts = text.split(None, 3)
    name = f"{parts[0]} {parts[1]}" if len(parts) >= 2 else parts[0]

    channel = "email"
    context = ""
    remaining = parts[2:] if len(parts) > 2 else []

    if remaining and remaining[0] in ("email", "linkedin", "inmail"):
        channel = remaining.pop(0)
    if remaining:
        context = " ".join(remaining)

    client.chat_postMessage(channel=dm_channel, text=f"✍️ Drafting {channel} for *{name}*…")

    draft = build_draft(name, channel=channel, context=context)

    client.chat_postMessage(
        channel=dm_channel,
        blocks=cards.draft_result_blocks(name, channel, draft, prospect_id=0),
        text=f"Draft for {name}",
    )


@app.command("/history")
def cmd_history(ack, body, client):
    ack()
    dm_channel = _dm(client, body["user_id"])
    client.chat_postMessage(channel=dm_channel, text=build_history(body["user_id"]))


@app.command("/stats")
def cmd_stats(ack, body, client):
    ack()
    dm_channel = _dm(client, body["user_id"])
    client.chat_postMessage(channel=dm_channel, text=build_stats(body["user_id"]))


@app.command("/digest")
def cmd_digest(ack, body, client):
    ack()
    user_id = body["user_id"]
    dm_channel = _dm(client, user_id)
    client.chat_postMessage(channel=dm_channel, text="🔄 Building your digest…")
    client.chat_postMessage(channel=dm_channel, text=build_digest(user_id=user_id))


@app.command("/nudges")
def cmd_nudges(ack, body, client):
    ack()
    user_id = body["user_id"]
    dm_channel = _dm(client, user_id)
    rows = db.get_history(user_id, limit=10)
    if not rows:
        client.chat_postMessage(channel=dm_channel, text="No nudge history yet. 🎯")
        return
    lines = []
    for row in rows:
        icon = "✅" if row["acked"] else "🔔"
        lines.append(f"{icon} *{row['contact']}* @ {row['company']} — _{row['nudge_type']}_ ({str(row['sent_at'])[:10]})\n> {row['message']}")
    client.chat_postMessage(channel=dm_channel, text="📋 *Your Nudge Log*\n\n" + "\n\n".join(lines))


# ═══════════════════════════════════════════════════════════════════════════
#  PROSPECT CARD ACTIONS
# ═══════════════════════════════════════════════════════════════════════════

# ── Draft buttons ──────────────────────────────────────────────────────────

@app.action("prospect_draft_email")
def action_draft_email(ack, body, client):
    ack()
    _handle_draft_action(body, client, "email")


@app.action("prospect_draft_linkedin")
def action_draft_linkedin(ack, body, client):
    ack()
    _handle_draft_action(body, client, "linkedin")


@app.action("prospect_draft_inmail")
def action_draft_inmail(ack, body, client):
    ack()
    _handle_draft_action(body, client, "inmail")


def _handle_draft_action(body: dict, client, channel: str):
    prospect_id = int(body["actions"][0]["value"])
    user_id = body["user"]["id"]
    dm_channel = _dm(client, user_id)

    prospect = db.get_prospect(prospect_id)
    if not prospect:
        client.chat_postMessage(channel=dm_channel, text="⚠️ Prospect not found.")
        return

    client.chat_postMessage(channel=dm_channel, text=f"✍️ Generating {channel} draft…")

    draft = build_draft_from_prospect(prospect, channel=channel, context=prospect.get("suggested_angle", ""))

    action_id = db.log_action(prospect_id, user_id, f"draft_{channel}", channel=channel, draft_content=draft)

    client.chat_postMessage(
        channel=dm_channel,
        blocks=cards.draft_result_blocks(
            prospect["contact_name"], channel, draft, prospect_id,
            action_id=action_id,
            base_url=config.WEB_BASE_URL,
        ),
        text=f"Draft for {prospect['contact_name']}",
    )


# ── Regenerate buttons ────────────────────────────────────────────────────

@app.action("regenerate_email")
def action_regen_email(ack, body, client):
    ack()
    _handle_draft_action(body, client, "email")


@app.action("regenerate_linkedin")
def action_regen_linkedin(ack, body, client):
    ack()
    _handle_draft_action(body, client, "linkedin")


@app.action("regenerate_inmail")
def action_regen_inmail(ack, body, client):
    ack()
    _handle_draft_action(body, client, "inmail")


# ── Disposition buttons ────────────────────────────────────────────────────

@app.action("prospect_accept")
def action_accept(ack, body, client):
    ack()
    _handle_disposition(body, client, "accepted")


@app.action("prospect_skip")
def action_skip(ack, body, client):
    ack()
    _handle_disposition(body, client, "skipped")


@app.action("prospect_ignore")
def action_ignore(ack, body, client):
    ack()
    _handle_disposition(body, client, "ignored")


def _handle_disposition(body: dict, client, status: str):
    prospect_id = int(body["actions"][0]["value"])
    user_id = body["user"]["id"]
    dm_channel = _dm(client, user_id)

    prospect = db.get_prospect(prospect_id)
    if not prospect:
        client.chat_postMessage(channel=dm_channel, text="⚠️ Prospect not found.")
        return

    # Update DB
    action_map = {"accepted": "accept", "skipped": "skip", "ignored": "ignore"}
    action_type = action_map.get(status, status)
    db.update_prospect_status(prospect_id, status)
    db.log_action(prospect_id, user_id, action_type)

    # Rebuild the entire message with this card resolved
    message_ts = prospect.get("message_ts", "")
    msg_channel = prospect.get("channel_id", dm_channel)

    if message_ts:
        new_blocks = rebuild_message_blocks(message_ts, msg_channel)
        if new_blocks:
            try:
                client.chat_update(channel=msg_channel, ts=message_ts, text="📋 Prospects", blocks=new_blocks)
            except Exception as exc:
                logging.warning(f"Could not update message: {exc}")

    emoji = {"accepted": "✅", "skipped": "⏭️", "ignored": "❌"}.get(status, "")
    client.chat_postMessage(
        channel=dm_channel,
        text=f"{emoji} *{prospect['contact_name']}* marked as *{status}*.",
    )


# ── Legacy action handlers ────────────────────────────────────────────────

@app.action("ack_nudge")
def action_ack_nudge(ack, body, client):
    ack()
    dm_channel = _dm(client, body["user"]["id"])
    nudge_id = int(body["actions"][0]["value"])
    db.acknowledge(nudge_id)
    client.chat_postMessage(channel=dm_channel, text="✅ Nudge marked as done.")


@app.action("draft_from_nudge")
def action_draft_from_nudge(ack, body, client):
    ack()
    dm_channel = _dm(client, body["user"]["id"])
    name = body["actions"][0]["value"]
    draft = build_draft(name)
    client.chat_postMessage(channel=dm_channel, text=f"✉️ *Draft for {name}*\n\n```{draft}```")


@app.action("regenerate_draft")
def action_regenerate_legacy(ack, body, client):
    ack()
    dm_channel = _dm(client, body["user"]["id"])
    value = body["actions"][0]["value"]
    name, _, context = value.partition("|||")
    draft = build_draft(name.strip(), context=context.strip())
    client.chat_postMessage(channel=dm_channel, text=f"🔄 *Regenerated draft for {name}*\n\n```{draft}```")


# ═══════════════════════════════════════════════════════════════════════════
#  SCHEDULER
# ═══════════════════════════════════════════════════════════════════════════

def _start_scheduler() -> BackgroundScheduler:
    scheduler = BackgroundScheduler()
    if config.SDR_CHANNEL_ID:
        scheduler.add_job(
            run_scheduled_digest, "cron",
            hour=config.DIGEST_HOUR, minute=0,
            args=[app, config.SDR_CHANNEL_ID],
            id="daily_digest", replace_existing=True,
        )
        logging.info(f"Daily digest scheduled at {config.DIGEST_HOUR}:00 → {config.SDR_CHANNEL_ID}")
    else:
        logging.warning("SDR_CHANNEL_ID not set — scheduled digest disabled")
    scheduler.start()
    return scheduler


# ═══════════════════════════════════════════════════════════════════════════
#  MAIN
# ═══════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    db.init_db()
    scheduler = _start_scheduler()
    logging.info("⚡ SDR Prospect Bot starting…")
    SocketModeHandler(app, config.SLACK_APP_TOKEN).start()
