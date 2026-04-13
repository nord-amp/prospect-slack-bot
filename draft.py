"""On-demand email drafting."""
from outreach_client import find_contact
from claude_client import draft_email


def build_draft(name: str, context: str = "") -> str:
    """Look up contact data then generate a personalised email draft."""
    contact = find_contact(name) or {"name": name, "title": "", "company": "", "last_contacted": ""}
    return draft_email(contact, context)
