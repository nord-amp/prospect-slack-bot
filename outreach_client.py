"""Backward-compat shim — delegates to connectors.outreach."""
from connectors.outreach import OutreachConnector

_c = OutreachConnector()

get_contacts_to_follow_up = lambda owner_id=None, limit=5: _c.get_prospects(limit=limit)
find_contact = _c.find_contact
