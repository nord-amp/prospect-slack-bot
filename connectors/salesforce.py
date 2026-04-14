"""Salesforce connector — PRIMARY source for SDR territory prospects.

Queries accounts assigned to the SDR (via SDR__c field), ranked by
6sense intent score and prospect score. Then pulls contacts from
those accounts.

When SALESFORCE_ACCESS_TOKEN is not set, returns mock data based on
real Amplitude Salesforce schema.
"""
import requests
import config
from typing import Optional


class SalesforceConnector:
    name = "salesforce"

    def is_configured(self) -> bool:
        return bool(config.SALESFORCE_ACCESS_TOKEN and config.SALESFORCE_INSTANCE_URL)

    def get_prospects(self, limit: int = 5, sdr_user_id: str = "") -> list[dict]:
        """Pull top prospects from SDR's territory accounts, ranked by intent."""
        if not self.is_configured():
            return _mock_prospects()[:limit]

        sf_uid = sdr_user_id or config.SALESFORCE_SDR_USER_ID
        try:
            # 1. Get top accounts assigned to this SDR, ranked by intent
            acct_query = (
                f"SELECT Id, Name, Industry, GTM_Segment__c, "
                f"accountBuyingStage6sense_Amplitude__c, "
                f"accountIntentScore6sense_Amplitude__c, "
                f"Prospect_Score__c, Days_since_last_human_activity__c, "
                f"Proposed_Territory__c "
                f"FROM Account "
                f"WHERE SDR__c = '{sf_uid}' "
                f"AND Type != 'Customer' "
                f"AND Has_Open_Opp__c = 0 "
                f"ORDER BY accountIntentScore6sense_Amplitude__c DESC NULLS LAST "
                f"LIMIT 10"
            )
            accounts = _soql(acct_query)
            if not accounts:
                return _mock_prospects()[:limit]

            # 2. For each top account, grab the best contact
            prospects = []
            for acct in accounts:
                acct_id = acct["Id"]
                contact_query = (
                    f"SELECT Id, Name, Title, Email "
                    f"FROM Contact "
                    f"WHERE AccountId = '{acct_id}' "
                    f"AND Email != null "
                    f"ORDER BY mkto71_Lead_Score__c DESC NULLS LAST "
                    f"LIMIT 1"
                )
                contacts = _soql(contact_query)
                if not contacts:
                    continue

                c = contacts[0]
                intent_score = acct.get("accountIntentScore6sense_Amplitude__c") or 0
                buying_stage = acct.get("accountBuyingStage6sense_Amplitude__c") or ""
                prospect_score = acct.get("Prospect_Score__c") or 0

                signals = []
                if buying_stage:
                    signals.append(f"6sense: {buying_stage}")
                if intent_score:
                    signals.append(f"Intent: {int(intent_score)}")
                if prospect_score:
                    signals.append(f"Prospect score: {int(prospect_score)}")

                days_inactive = acct.get("Days_since_last_human_activity__c")
                last_activity = f"{int(days_inactive)} days ago" if days_inactive else ""

                prospects.append({
                    "name": c.get("Name", ""),
                    "title": c.get("Title", ""),
                    "company": acct.get("Name", ""),
                    "email": c.get("Email", ""),
                    "linkedin_url": "",
                    "intent_signals": " | ".join(signals),
                    "last_contacted": last_activity,
                    "account_industry": acct.get("Industry", ""),
                    "buying_stage": buying_stage,
                    "intent_score": intent_score,
                    "prospect_score": prospect_score,
                    "gtm_segment": acct.get("GTM_Segment__c", ""),
                    "territory": acct.get("Proposed_Territory__c", ""),
                    "source": "salesforce",
                })

                if len(prospects) >= limit:
                    break

            return prospects if prospects else _mock_prospects()[:limit]

        except Exception as exc:
            print(f"[salesforce] get_prospects error: {exc}")
            return _mock_prospects()[:limit]

    def enrich(self, prospect: dict) -> dict:
        """Add account context to an existing prospect."""
        company = prospect.get("company", "")
        if not company or not self.is_configured():
            return prospect

        try:
            query = (
                f"SELECT Industry, GTM_Segment__c, "
                f"accountBuyingStage6sense_Amplitude__c, "
                f"accountIntentScore6sense_Amplitude__c, "
                f"Prospect_Score__c, Proposed_Territory__c "
                f"FROM Account WHERE Name = '{_escape(company)}' LIMIT 1"
            )
            records = _soql(query)
            if records:
                acct = records[0]
                prospect["account_industry"] = acct.get("Industry", "")
                prospect["gtm_segment"] = acct.get("GTM_Segment__c", "")
                prospect["buying_stage"] = acct.get("accountBuyingStage6sense_Amplitude__c", "")
                prospect["intent_score"] = acct.get("accountIntentScore6sense_Amplitude__c", 0)
                prospect["prospect_score"] = acct.get("Prospect_Score__c", 0)
        except Exception as exc:
            print(f"[salesforce] enrich error for {company}: {exc}")

        return prospect


# ── API helpers ─────────────────────────────────────────────────────────────

def _soql(query: str) -> list[dict]:
    """Execute a SOQL query and return records."""
    resp = requests.get(
        f"{config.SALESFORCE_INSTANCE_URL}/services/data/v59.0/query",
        headers={
            "Authorization": f"Bearer {config.SALESFORCE_ACCESS_TOKEN}",
            "Content-Type": "application/json",
        },
        params={"q": query},
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json().get("records", [])


def _escape(s: str) -> str:
    return s.replace("'", "\\'")


# ── Mock data (based on real Amplitude SF schema) ──────────────────────────

def _mock_prospects() -> list[dict]:
    """Mock data modeled on real Amplitude SDR territory accounts."""
    return [
        {
            "name": "Cathleen Swallow",
            "title": "Director of Product Management",
            "company": "AppFolio",
            "email": "cathleen.swallow@appfolio.com",
            "linkedin_url": "",
            "city": "Santa Barbara",
            "state": "CA",
            "country": "US",
            "geo": "AMER",
            "intent_signals": "6sense: Purchase | Intent: 92 | Prospect score: 37",
            "last_contacted": "0 days ago",
            "account_industry": "Enterprise Resource Planning (ERP) Software",
            "buying_stage": "Purchase",
            "intent_score": 92,
            "prospect_score": 37,
            "source": "salesforce",
        },
        {
            "name": "Ralph Castro",
            "title": "Vice President, Products",
            "company": "DreamHost",
            "email": "ralph.castro@dreamhost.com",
            "linkedin_url": "",
            "city": "Los Angeles",
            "state": "CA",
            "country": "US",
            "geo": "AMER",
            "intent_signals": "6sense: Decision | Intent: 82 | Prospect score: 30",
            "last_contacted": "31 days ago",
            "account_industry": "B2B",
            "buying_stage": "Decision",
            "intent_score": 82,
            "prospect_score": 30,
            "source": "salesforce",
        },
        {
            "name": "Amanda Rosenberg",
            "title": "Head of Marketing Analytics",
            "company": "Recurly",
            "email": "arosenberg@recurly.com",
            "linkedin_url": "",
            "city": "San Francisco",
            "state": "CA",
            "country": "US",
            "geo": "AMER",
            "intent_signals": "6sense: Decision | Intent: 83 | Prospect score: 40",
            "last_contacted": "0 days ago",
            "account_industry": "Financial Software",
            "buying_stage": "Decision",
            "intent_score": 83,
            "prospect_score": 40,
            "source": "salesforce",
        },
        {
            "name": "Jonathan Stull",
            "title": "President & Chief Product Officer",
            "company": "Handshake",
            "email": "jonathan@joinhandshake.com",
            "linkedin_url": "",
            "city": "San Francisco",
            "state": "CA",
            "country": "US",
            "geo": "AMER",
            "intent_signals": "6sense: Decision | Intent: 79 | Prospect score: 38",
            "last_contacted": "21 days ago",
            "account_industry": "Financial Software",
            "buying_stage": "Decision",
            "intent_score": 79,
            "prospect_score": 38,
            "source": "salesforce",
        },
        {
            "name": "Brock Blake",
            "title": "Founder & CEO",
            "company": "Lendio",
            "email": "bblake@lendio.com",
            "linkedin_url": "",
            "city": "Lehi",
            "state": "UT",
            "country": "US",
            "geo": "AMER",
            "intent_signals": "6sense: Awareness | Intent: 48 | Prospect score: 24",
            "last_contacted": "10 days ago",
            "account_industry": "Banking",
            "buying_stage": "Awareness",
            "intent_score": 48,
            "prospect_score": 24,
            "source": "salesforce",
        },
    ]
