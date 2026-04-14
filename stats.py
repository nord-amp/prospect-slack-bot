"""Format /stats output from prospect data."""
import db


def build_stats(user_id: str, days: int = 7) -> str:
    s = db.get_user_stats(user_id, days=days)

    total = s.get("total_surfaced", 0) or 0
    if total == 0:
        return "No prospects surfaced in the last 7 days. Use `/prospects` to get started! 🎯"

    accepted = s.get("accepted", 0) or 0
    skipped = s.get("skipped", 0) or 0
    ignored = s.get("ignored", 0) or 0
    pending = s.get("pending", 0) or 0
    d = s.get("drafts", {})
    emails = d.get("emails", 0) or 0
    linkedin = d.get("linkedin", 0) or 0
    inmail = d.get("inmail", 0) or 0

    acceptance_rate = f"{accepted / total * 100:.0f}%" if total > 0 else "—"

    return (
        f"📊 *Your Stats (last {days} days)*\n\n"
        f"*Prospects surfaced:* {total}\n"
        f"✅ Accepted: {accepted}  |  ⏭️ Skipped: {skipped}  |  ❌ Ignored: {ignored}  |  🔔 Pending: {pending}\n"
        f"*Acceptance rate:* {acceptance_rate}\n\n"
        f"*Drafts generated:*\n"
        f"✉️ Email: {emails}  |  💬 LinkedIn: {linkedin}  |  📩 InMail: {inmail}\n"
        f"*Total drafts:* {emails + linkedin + inmail}"
    )
