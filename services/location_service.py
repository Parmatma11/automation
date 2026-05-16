"""Location API service."""

from __future__ import annotations

from typing import Any

from config.settings import Settings
from core.exceptions import ParsingFailure
from core.request_client import RequestClient


class LocationService:
    """Fetch dynamic locations for signup payloads."""

    def __init__(self, client: RequestClient, settings: Settings) -> None:
        self.client = client
        self.settings = settings

    def search_first(self, query: str) -> dict[str, Any] | None:
        step = "signup.location_search"
        response = self.client.get(
            self.settings.urls.locations,
            step=step,
            params={"q": query},
            expected_statuses=(200,),
        )
        payload = self.client.json(response, step=step)
        items = self._extract_items(payload)
        if not items:
            raise ParsingFailure("No location search results", step=step, context={"query": query, "payload": payload})
        return items[0]

    @staticmethod
    def _extract_items(payload: dict[str, Any]) -> list[dict[str, Any]]:
        candidates = payload.get("locations") or payload.get("data") or payload.get("results") or payload.get("items")
        if isinstance(candidates, list):
            return [item for item in candidates if isinstance(item, dict)]
        if isinstance(candidates, dict):
            nested = candidates.get("items") or candidates.get("results")
            if isinstance(nested, list):
                return [item for item in nested if isinstance(item, dict)]
        return []
