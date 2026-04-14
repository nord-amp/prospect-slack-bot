"""Outreach connector — primary source for prospect lists."""
import requests
import config
from typing import Optional


_BASE = "https://api.outreach.io/api/v2"


class OutreachConnector:
    name = "outreach"

    def is_configured(self) -> bool:
        return bool(config.OUTREACH_API_KEY)

    def get_prospects(self, limit: int = 5) -> list[dict]:
        if not self.is_configured():
            return _mock_contacts()[:limit]
        try:
            resp = requests.get(
                f"{_BASE}/prospects",
                headers=_headers(),
                params={"filter[sequenceStateState]": "active", "page[limit]": limit},
                timeout=10,
            )
            resp.raise_for_status()
            return [_parse(d) for d in resp.json().get("data", [])]
        except Exception as exc:
            print(f"[outreach] get_prospects error: {exc}")
            return _mock_contacts()[:limit]

    def enrich(self, prospect: dict) -> dict:
        """Outreach doesn't enrich — it's the primary source."""
        return prospect

    def find_contact(self, name: str) -> Optional[dict]:
        if not self.is_configured():
            first, *rest = name.split()
            return {
                "name": name,
                "title": "VP of Engineering",
                "company": "Acme Corp",
                "email": f"{first.lower()}.{rest[0].lower() if rest else 'x'}@acme.com",
                "last_contacted": "2024-01-10",
                "source": "outreach",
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
            return _parse(data[0]) if data else None
        except Exception as exc:
            print(f"[outreach] find_contact error: {exc}")
            return None


# ── helpers ─────────────────────────────────────────────────────────────────

def _headers() -> dict:
    return {
        "Authorization": f"Bearer {config.OUTREACH_API_KEY}",
        "Content-Type": "application/vnd.api+json",
    }


def _parse(d: dict) -> dict:
    attrs = d.get("attributes", {})
    emails = attrs.get("emails") or []
    return {
        "name": f"{attrs.get('firstName', '')} {attrs.get('lastName', '')}".strip(),
        "title": attrs.get("title", ""),
        "company": attrs.get("company", ""),
        "email": emails[0] if emails else "",
        "last_contacted": attrs.get("lastContactedAt", ""),
        "sequence_state": attrs.get("sequenceStateState", ""),
        "source": "outreach",
    }


def _mock_contacts() -> list[dict]:
    return [
        {"name": "Sarah Chen", "title": "VP Engineering", "company": "TechCorp", "email": "sarah@techcorp.com", "last_contacted": "2024-01-05", "sequence_state": "active", "source": "outreach"},
        {"name": "Marcus Johnson", "title": "CTO", "company": "DataFlow Inc", "email": "marcus@dataflow.io", "last_contacted": "2024-01-03", "sequence_state": "active", "source": "outreach"},
        {"name": "Priya Sharma", "title": "Head of IT", "company": "CloudBase", "email": "priya@cloudbase.io", "last_contacted": "2023-12-28", "sequence_state": "active", "source": "outreach"},
        {"name": "James Okafor", "title": "Director of Operations", "company": "Nexus Systems", "email": "james@nexussystems.com", "last_contacted": "2024-01-01", "sequence_state": "active", "source": "outreach"},
        {"name": "Elena Vasquez", "title": "COO", "company": "Streamline AI", "email": "elena@streamlineai.com", "last_contacted": "2023-12-30", "sequence_state": "active", "source": "outreach"},
    ]
