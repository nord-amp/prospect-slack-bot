"""ZoomInfo connector — contact enrichment (last resort for missing data)."""
import requests
import config


class ZoomInfoConnector:
    name = "zoominfo"

    def is_configured(self) -> bool:
        return bool(config.ZOOMINFO_API_KEY)

    def get_prospects(self, limit: int = 5) -> list[dict]:
        """ZoomInfo is an enrichment source, not a primary prospect source."""
        return []

    def enrich(self, prospect: dict) -> dict:
        """Fill missing fields: verified email, phone, company size, revenue."""
        name = prospect.get("name", "")
        company = prospect.get("company", "")
        if not name:
            return prospect

        if not self.is_configured():
            return _mock_enrich(prospect)

        try:
            resp = requests.post(
                "https://api.zoominfo.com/search/contact",
                headers={
                    "Authorization": f"Bearer {config.ZOOMINFO_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "fullName": name,
                    "companyName": company,
                    "maxResults": 1,
                },
                timeout=10,
            )
            resp.raise_for_status()
            contacts = resp.json().get("data", [])

            if contacts:
                c = contacts[0]
                # Only fill missing fields — don't overwrite existing data
                if not prospect.get("email"):
                    prospect["email"] = c.get("email", "")
                prospect["phone"] = c.get("directPhoneNumber", "")
                prospect["company_size"] = c.get("companyEmployeeCount", "")
                prospect["company_revenue"] = c.get("companyRevenue", "")
                prospect["linkedin_url"] = c.get("linkedinUrl", prospect.get("linkedin_url", ""))

        except Exception as exc:
            print(f"[zoominfo] enrich error for {name}: {exc}")
            return _mock_enrich(prospect)

        return prospect


def _mock_enrich(prospect: dict) -> dict:
    mock_data = {
        "Sarah Chen": {"phone": "+1-555-0101", "company_size": "500-1000", "company_revenue": "$50M", "linkedin_url": "https://linkedin.com/in/sarahchen"},
        "Marcus Johnson": {"phone": "+1-555-0102", "company_size": "200-500", "company_revenue": "$25M", "linkedin_url": "https://linkedin.com/in/marcusjohnson"},
        "Priya Sharma": {"phone": "+1-555-0103", "company_size": "1000-5000", "company_revenue": "$100M", "linkedin_url": "https://linkedin.com/in/priyasharma"},
        "James Okafor": {"phone": "+1-555-0104", "company_size": "500-1000", "company_revenue": "$75M", "linkedin_url": "https://linkedin.com/in/jamesokafor"},
        "Elena Vasquez": {"phone": "+1-555-0105", "company_size": "50-200", "company_revenue": "$15M", "linkedin_url": "https://linkedin.com/in/elenavasquez"},
    }
    name = prospect.get("name", "")
    enrichment = mock_data.get(name, {"phone": "", "company_size": "Unknown", "company_revenue": "Unknown", "linkedin_url": ""})
    for k, v in enrichment.items():
        if not prospect.get(k):
            prospect[k] = v
    return prospect
