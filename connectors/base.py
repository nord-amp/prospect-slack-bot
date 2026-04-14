"""Base protocol for all data connectors."""
from __future__ import annotations
from typing import Protocol


class Connector(Protocol):
    """Every connector exposes the same interface.

    - ``is_configured`` checks whether credentials are present.
    - ``get_prospects`` returns a *fresh* list of contacts to surface.
    - ``enrich`` adds extra fields to an *existing* prospect dict.
    """

    name: str

    def is_configured(self) -> bool: ...

    def get_prospects(self, limit: int = 5) -> list[dict]: ...

    def enrich(self, prospect: dict) -> dict: ...
