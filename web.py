"""FastAPI web layer — draft redirects and future dashboard.

Routes:
  GET /draft/{action_id}         → redirects to Gmail compose with draft pre-filled
  GET /linkedin/{prospect_id}    → redirects to prospect's LinkedIn profile
  GET /health                    → health check for deployment monitoring
  GET /docs                      → auto-generated Swagger UI
"""
from urllib.parse import quote
from fastapi import FastAPI, HTTPException
from fastapi.responses import RedirectResponse
import db

app = FastAPI(
    title="SDR Prospect Bot",
    description="Web companion for the SDR Slack bot — draft redirects and dashboards",
    version="0.1.0",
)


@app.on_event("startup")
def startup():
    db.init_db()


# ── Draft redirects ─────────────────────────────────────────────────────────

@app.get("/draft/{action_id}")
def open_draft(action_id: int):
    """Redirect to Gmail compose with the draft email pre-filled.

    Only works for email drafts — LinkedIn/InMail drafts return the text directly.
    """
    with db._conn() as conn:
        row = conn.execute(
            """SELECT pa.action_type, pa.channel, pa.draft_content, p.email, p.contact_name
               FROM prospect_actions pa
               JOIN prospects p ON pa.prospect_id = p.id
               WHERE pa.id = ?""",
            (action_id,),
        ).fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="Draft not found")

    # Convert row to dict depending on DB backend
    if hasattr(row, "keys"):
        r = dict(row)
    else:
        r = {
            "action_type": row[0],
            "channel": row[1],
            "draft_content": row[2],
            "email": row[3],
            "contact_name": row[4],
        }

    draft = r["draft_content"] or ""
    email = r["email"] or ""
    channel = r["channel"] or ""

    if channel == "email":
        # Parse subject and body from draft
        subject, body = _parse_email_draft(draft)
        gmail_url = (
            f"https://mail.google.com/mail/?view=cm"
            f"&to={quote(email)}"
            f"&su={quote(subject)}"
            f"&body={quote(body)}"
        )
        return RedirectResponse(url=gmail_url)

    elif channel == "linkedin":
        # Can't pre-fill LinkedIn messages, so show the draft as plain text
        return {
            "type": "linkedin_connection_request",
            "contact": r["contact_name"],
            "draft": draft,
            "instruction": "Copy this text and paste it into the LinkedIn connection request note.",
        }

    elif channel == "inmail":
        return {
            "type": "linkedin_inmail",
            "contact": r["contact_name"],
            "draft": draft,
            "instruction": "Copy this text and paste it into a LinkedIn InMail.",
        }

    raise HTTPException(status_code=400, detail=f"Unknown channel: {channel}")


@app.get("/linkedin/{prospect_id}")
def open_linkedin(prospect_id: int):
    """Redirect to the prospect's LinkedIn profile."""
    prospect = db.get_prospect(prospect_id)
    if not prospect:
        raise HTTPException(status_code=404, detail="Prospect not found")

    linkedin_url = prospect.get("linkedin_url", "")
    if not linkedin_url:
        name = quote(prospect.get("contact_name", ""))
        company = quote(prospect.get("company", ""))
        linkedin_url = f"https://www.linkedin.com/search/results/people/?keywords={name}%20{company}"

    return RedirectResponse(url=linkedin_url)


# ── Health check ────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    return {"status": "ok", "service": "sdr-prospect-bot"}


# ── Helpers ─────────────────────────────────────────────────────────────────

def _parse_email_draft(draft: str) -> tuple[str, str]:
    """Extract subject and body from a draft formatted as 'Subject: ...\n\n...'"""
    lines = draft.strip().split("\n", 1)
    subject = ""
    body = draft

    if lines and lines[0].lower().startswith("subject:"):
        subject = lines[0].split(":", 1)[1].strip()
        body = lines[1].strip() if len(lines) > 1 else ""

    return subject, body
