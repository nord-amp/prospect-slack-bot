"""Outreach API client.

If OUTREACH_API_KEY is not set, all functions return mock data so the bot
works locally without a real token during development.
"""
import requests
import config
from typing import Optional

_BASE = "https://api.outreach.io/api/v2"


def _headers() -> dict:
    return {
        "Authorization": f"Bearer {config.OUTREACH_API_KEY}",
        "Content-Type": "application/vnd.api+json",
    }


# ── Public API ──────────────────────────────────────────────────────────────

def get_contacts_to_follow_up(owner_id: Optional[str] = None, limit: int = 5) -> list[dict]:
    """Return contacts that are due for follow-up (active sequences, overdue steps)."""
    if not config.OUTREACH_API_KEY:
        return _mock_contacts()[:limit]

    params: dict = {
        "filter[sequenceStateState]": "active",
        "page[limit]": limit,
    }
    if owner_id:
        params["filter[ownerId]"] = owner_id

    try:
        resp = requests.get(f"{_BASE}/prospects", headers=_headers(), params=params, timeout=10)
        resp.raise_for_status()
        return [_parse_prospect(d) for d in resp.json().get("data", [])]
    except Exception as exc:
        print(f"[outreach] API error: {exc} — falling back to mock data")
        return _mock_contacts()[:limit]


def find_contact(name: str) -> Optional[dict]:
    """Look up a single contact by name."""
    if not config.OUTREACH_API_KEY:
        # Return a plausible mock for any name
        first, *rest = name.split()
        return {
            "name": name,
            "title": "VP of Engineering",
            "company": "Acme Corp",
            "email": f"{first.lower()}.{rest[0].lower() if rest else 'x'}@acme.com",
            "last_contacted": "2024-01-10",
        }

    try:
        resp = requests.get(
            f"{_BASE}/prospects",
            headers=_headers(),
            params={"filter[name]": name, "page[limit]": 1},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json().get("data", [])
        return _parse_prospect(data[0]) if data else None
    except Exception as exc:
        print(f"[outreach] find_contact error: {exc}")
        return None


# ── Helpers ─────────────────────────────────────────────────────────────────

def _parse_prospect(d: dict) -> dict:
    attrs = d.get("attributes", {})
    emails = attrs.get("emails") or []
    return {
        "name": f"{attrs.get('firstName', '')} {attrs.get('lastName', '')}".strip(),
        "title": attrs.get("title", ""),
        "company": attrs.get("company", ""),
        "email": emails[0] if emails else "",
        "last_contacted": attrs.get("lastContactedAt", ""),
        "sequence_state": attrs.get("sequenceStateState", ""),
    }


def _mock_contacts() -> list[dict]:
    return [
        {
            "name": "Sarah Chen",
            "title": "VP Engineering",
            "company": "TechCorp",
            "email": "sarah@techcorp.com",
            "last_contacted": "2024-01-05",
            "sequence_state": "active",
        },
        {
            "name": "Marcus Johnson",
            "title": "CTO",
            "company": "DataFlow Inc",
            "email": "marcus@dataflow.io",
            "last_contacted": "2024-01-03",
            "sequence_state": "active",
        },
        {
            "name": "Priya Sharma",
            "title": "Head of IT",
            "company": "CloudBase",
            "email": "priya@cloudbase.io",
            "last_contacted": "2023-12-28",
            "sequence_state": "active",
        },
        {
            "name": "James Okafor",
            "title": "Director of Operations",
            "company": "Nexus Systems",
            "email": "james@nexussystems.com",
            "last_contacted": "2024-01-01",
            "sequence_state": "active",
        },
        {
            "name": "Elena Vasquez",
            "title": "COO",
            "company": "Streamline AI",
            "email": "elena@streamlineai.com",
            "last_contacted": "2023-12-30",
            "sequence_state": "active",
        },
    ]
