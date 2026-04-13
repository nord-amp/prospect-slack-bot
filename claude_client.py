"""Claude API helpers for drafting and summarising."""
import anthropic
import config

_client: anthropic.Anthropic | None = None


def _get() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    return _client


# ── Public helpers ──────────────────────────────────────────────────────────

def draft_email(contact: dict, context: str = "") -> str:
    """Generate a personalised cold outreach email."""
    prompt = f"""You are an expert SDR writing concise, personalised outreach emails.

Contact:
- Name: {contact.get('name', 'Unknown')}
- Title: {contact.get('title', '')}
- Company: {contact.get('company', '')}
- Last contacted: {contact.get('last_contacted') or 'Never'}

SDR context: {context or 'None'}

Write a cold outreach email (subject line + body):
- Under 150 words total
- Lead with a relevant insight about their role or company, not a generic opener
- One clear, low-friction CTA (15-min call, quick question, etc.)
- No "Hope this finds you well" or similar filler

Format exactly as:
Subject: [subject]

[body]"""

    response = _get().messages.create(
        model="claude-opus-4-6",
        max_tokens=500,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.content[0].text


def digest_summary(contacts: list[dict]) -> str:
    """Produce a punchy digest briefing from a list of contacts."""
    lines = "\n".join(
        f"- {c['name']} ({c['title']} @ {c['company']}) — last contacted: {c.get('last_contacted') or 'never'}"
        for c in contacts
    )

    prompt = f"""You are an SDR coach. These contacts need follow-up today:

{lines}

Write a brief daily digest (3–5 sentences) that:
1. Highlights the top 2–3 priority contacts and a specific reason to reach out now
2. Suggests the sharpest outreach angle for each
3. Ends with a one-line motivational push

Use Slack markdown (*bold*, _italic_). Be punchy, not generic."""

    response = _get().messages.create(
        model="claude-opus-4-6",
        max_tokens=400,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.content[0].text


def nudge_message(contact: dict, nudge_type: str) -> str:
    """Generate a short Slack nudge for a specific workflow scenario."""
    prompts = {
        "overdue_step": (
            f"Write a 1–2 sentence Slack nudge reminding an SDR to complete their "
            f"overdue sequence step with {contact['name']} at {contact['company']}. "
            "Be direct and specific."
        ),
        "cold_contact": (
            f"Write a 1–2 sentence Slack nudge suggesting an SDR re-engage "
            f"{contact['name']} ({contact['title']} at {contact['company']}) "
            "who has gone cold. Include one quick angle they could use."
        ),
        "follow_up": (
            f"Write a 1–2 sentence Slack nudge reminding an SDR to follow up with "
            f"{contact['name']} at {contact['company']}. Keep it action-oriented."
        ),
    }

    response = _get().messages.create(
        model="claude-opus-4-6",
        max_tokens=120,
        messages=[{"role": "user", "content": prompts.get(nudge_type, prompts["follow_up"])}],
    )
    return response.content[0].text
