"""Format /history output from the prospect_actions audit trail."""
import db


def build_history(user_id: str, limit: int = 15) -> str:
    rows = db.get_user_action_history(user_id, limit=limit)

    if not rows:
        return "No activity yet. Use `/prospects` to get started! 🎯"

    lines = []
    for r in rows:
        icon = {
            "draft_email": "✉️",
            "draft_linkedin": "💬",
            "draft_inmail": "📩",
            "accept": "✅",
            "skip": "⏭️",
            "ignore": "❌",
        }.get(r["action_type"], "❓")

        date = r["created_at"][:10] if r["created_at"] else ""
        lines.append(f"{icon} *{r['contact_name']}* @ {r['company']} — _{r['action_type']}_ ({date})")

    return "📋 *Your Prospect Activity*\n\n" + "\n".join(lines)
