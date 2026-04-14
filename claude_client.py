"""Claude API helpers for drafting, summarising, and angle generation."""
import anthropic
import config

_client: anthropic.Anthropic | None = None


def _get() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    return _client


# ── Drafting ────────────────────────────────────────────────────────────────

def draft_email(contact: dict, context: str = "") -> str:
    """Cold outreach email — subject + body, ~150 words."""
    prompt = f"""You are an expert SDR writing concise, personalised outreach emails.

Contact:
- Name: {contact.get('contact_name') or contact.get('name', 'Unknown')}
- Title: {contact.get('title', '')}
- Company: {contact.get('company', '')}
- Last contacted: {contact.get('last_contacted') or 'Never'}
- Intent signals: {contact.get('intent_signals', '')}
- Internal intel: {contact.get('internal_intel', '')}

SDR context: {context or 'None'}

Write a cold outreach email (subject line + body):
- Under 150 words total
- Lead with a relevant insight about their role or company, not a generic opener
- One clear, low-friction CTA (15-min call, quick question, etc.)
- No "Hope this finds you well" or similar filler

Format exactly as:
Subject: [subject]

[body]"""

    return _call(prompt, max_tokens=500)


def draft_linkedin(contact: dict, context: str = "") -> str:
    """LinkedIn connection request — 300 chars max, casual/professional."""
    prompt = f"""You are an expert SDR writing LinkedIn connection requests.

Contact:
- Name: {contact.get('contact_name') or contact.get('name', 'Unknown')}
- Title: {contact.get('title', '')}
- Company: {contact.get('company', '')}
- Intent signals: {contact.get('intent_signals', '')}
- Internal intel: {contact.get('internal_intel', '')}

SDR context: {context or 'None'}

Write a LinkedIn connection request note:
- MUST be under 300 characters (this is a hard limit)
- Casual but professional tone
- Mention something specific about them (role, company, mutual interest)
- No sales pitch — just a reason to connect
- No greeting like "Hi [Name]," — LinkedIn already shows who it's from"""

    return _call(prompt, max_tokens=150)


def draft_inmail(contact: dict, context: str = "") -> str:
    """LinkedIn InMail — subject + body, more formal, ~300 words."""
    prompt = f"""You are an expert SDR writing LinkedIn InMail messages.

Contact:
- Name: {contact.get('contact_name') or contact.get('name', 'Unknown')}
- Title: {contact.get('title', '')}
- Company: {contact.get('company', '')}
- Last contacted: {contact.get('last_contacted') or 'Never'}
- Intent signals: {contact.get('intent_signals', '')}
- Internal intel: {contact.get('internal_intel', '')}
- Account industry: {contact.get('account_industry', '')}

SDR context: {context or 'None'}

Write a LinkedIn InMail (subject + body):
- Under 300 words
- More formal than a connection request, but still human
- Can reference specific business challenges or industry trends
- Include a clear CTA
- Don't start with "I hope this message finds you well"

Format exactly as:
Subject: [subject]

[body]"""

    return _call(prompt, max_tokens=600)


# ── Enrichment ──────────────────────────────────────────────────────────────

def generate_angle(prospect: dict) -> str:
    """Given enriched prospect data, generate a 1-2 sentence outreach angle."""
    prompt = f"""You are an SDR coach. Based on all available data about this prospect, write a 1-2 sentence suggested outreach angle.

Prospect data:
- Name: {prospect.get('name', '')}
- Title: {prospect.get('title', '')}
- Company: {prospect.get('company', '')}
- Intent signals: {prospect.get('intent_signals', '')}
- Internal intel: {prospect.get('internal_intel', '')}
- Account industry: {prospect.get('account_industry', '')}
- Opp stage: {prospect.get('opp_stage', '')}
- Company size: {prospect.get('company_size', '')}

Write exactly 1-2 sentences. Be specific — mention the company, their likely pain point, and the best hook. No bullet points."""

    return _call(prompt, max_tokens=150)


# ── Digest (kept for backward compat) ──────────────────────────────────────

def digest_summary(contacts: list[dict]) -> str:
    lines = "\n".join(
        f"- {c.get('contact_name') or c.get('name', '?')} ({c.get('title', '')} @ {c.get('company', '')}) — last contacted: {c.get('last_contacted') or 'never'}"
        for c in contacts
    )

    prompt = f"""You are an SDR coach. These contacts need follow-up today:

{lines}

Write a brief daily digest (3-5 sentences) that:
1. Highlights the top 2-3 priority contacts and a specific reason to reach out now
2. Suggests the sharpest outreach angle for each
3. Ends with a one-line motivational push

Use Slack markdown (*bold*, _italic_). Be punchy, not generic."""

    return _call(prompt, max_tokens=400)


def nudge_message(contact: dict, nudge_type: str) -> str:
    prompts = {
        "overdue_step": (
            f"Write a 1-2 sentence Slack nudge reminding an SDR to complete their "
            f"overdue sequence step with {contact.get('name', '?')} at {contact.get('company', '?')}. "
            "Be direct and specific."
        ),
        "cold_contact": (
            f"Write a 1-2 sentence Slack nudge suggesting an SDR re-engage "
            f"{contact.get('name', '?')} ({contact.get('title', '')} at {contact.get('company', '?')}) "
            "who has gone cold. Include one quick angle they could use."
        ),
        "follow_up": (
            f"Write a 1-2 sentence Slack nudge reminding an SDR to follow up with "
            f"{contact.get('name', '?')} at {contact.get('company', '?')}. Keep it action-oriented."
        ),
    }
    return _call(prompts.get(nudge_type, prompts["follow_up"]), max_tokens=120)


# ── internal ────────────────────────────────────────────────────────────────

def _call(prompt: str, max_tokens: int = 500) -> str:
    response = _get().messages.create(
        model="claude-opus-4-6",
        max_tokens=max_tokens,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.content[0].text
