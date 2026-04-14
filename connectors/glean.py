"""Glean connector — internal knowledge and competitive intel."""
import requests
import config


class GleanConnector:
    name = "glean"

    def is_configured(self) -> bool:
        return bool(config.GLEAN_API_KEY)

    def get_prospects(self, limit: int = 5) -> list[dict]:
        """Glean is an enrichment source, not a primary prospect source."""
        return []

    def enrich(self, prospect: dict) -> dict:
        """Search Glean for internal knowledge about the prospect's company."""
        company = prospect.get("company", "")
        name = prospect.get("name", "")
        if not company:
            return prospect

        if not self.is_configured():
            return _mock_enrich(prospect)

        try:
            resp = requests.post(
                f"https://{config.GLEAN_INSTANCE}-be.glean.com/api/v1/search",
                headers={
                    "Authorization": f"Bearer {config.GLEAN_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "query": f"{company} {name}",
                    "pageSize": 3,
                },
                timeout=10,
            )
            resp.raise_for_status()
            results = resp.json().get("results", [])

            if results:
                snippets = [r.get("snippets", [{}])[0].get("snippet", "") for r in results[:3] if r.get("snippets")]
                prospect["internal_intel"] = " | ".join(s for s in snippets if s)[:500]
            else:
                prospect["internal_intel"] = ""

        except Exception as exc:
            print(f"[glean] enrich error for {company}: {exc}")
            return _mock_enrich(prospect)

        return prospect


def _mock_enrich(prospect: dict) -> dict:
    mock_intel = {
        "TechCorp": "Internal doc mentions TechCorp evaluating CI/CD tools. Engineering blog posted about scaling challenges last month.",
        "DataFlow Inc": "Competitor lost this account in Q3. Decision maker is data-driven, prefers ROI-focused pitch.",
        "CloudBase": "Active customer of competitor X. QBR notes indicate frustration with support response times.",
        "Nexus Systems": "No internal mentions found. Net-new account.",
        "Streamline AI": "Mentioned in partner channel — potential co-sell opportunity with their AI platform team.",
    }
    company = prospect.get("company", "")
    prospect["internal_intel"] = mock_intel.get(company, "No internal notes found.")
    return prospect
