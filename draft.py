"""Channel-aware email/LinkedIn/InMail drafting."""
from connectors.outreach import OutreachConnector
import claude_client


_outreach = OutreachConnector()

# Map of channel → Claude draft function
_DRAFTERS = {
    "email": claude_client.draft_email,
    "linkedin": claude_client.draft_linkedin,
    "inmail": claude_client.draft_inmail,
}


def build_draft(name: str, channel: str = "email", context: str = "") -> str:
    """Look up contact data then generate a draft for the given channel."""
    contact = _outreach.find_contact(name) or {"name": name, "title": "", "company": "", "last_contacted": ""}
    drafter = _DRAFTERS.get(channel, claude_client.draft_email)
    return drafter(contact, context)


def build_draft_from_prospect(prospect: dict, channel: str = "email", context: str = "") -> str:
    """Generate a draft using already-enriched prospect data (from DB)."""
    drafter = _DRAFTERS.get(channel, claude_client.draft_email)
    return drafter(prospect, context)
