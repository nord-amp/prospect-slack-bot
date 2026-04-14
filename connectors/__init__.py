"""Connector registry — import all connectors and expose helpers."""
from __future__ import annotations
from connectors.outreach import OutreachConnector
from connectors.salesforce import SalesforceConnector
from connectors.glean import GleanConnector
from connectors.zoominfo import ZoomInfoConnector


def get_all_connectors() -> list:
    return [
        SalesforceConnector(),
        OutreachConnector(),
        GleanConnector(),
        ZoomInfoConnector(),
    ]


def get_prospect_source() -> SalesforceConnector:
    """Salesforce is the single source of truth for SDR territory accounts."""
    return SalesforceConnector()


def get_enrichers() -> list:
    """Connectors used to enrich prospects after the primary source."""
    return [
        OutreachConnector(),  # add sequence state
        GleanConnector(),     # add internal intel
        ZoomInfoConnector(),  # fill missing fields (last resort)
    ]
