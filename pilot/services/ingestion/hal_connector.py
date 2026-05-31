"""Fetches cruise, ship, excursion, and port data from the HAL search API."""

import asyncio
from datetime import date, timedelta
from typing import Any
import httpx
import structlog
from tenacity import retry, stop_after_attempt, wait_exponential

from shared.config import get_settings
from shared.models import Cruise, Ship, Excursion, Port, Itinerary, CabinCategory

log = structlog.get_logger(__name__)
settings = get_settings()

_HEADERS = {
    "Accept": "application/json",
    "User-Agent": "HAL-SearchAgent/1.0",
    "Accept-Language": "en-US,en;q=0.9",
}

# Default search payload — mirrors what the HAL site sends
_DEFAULT_SEARCH_PAYLOAD: dict[str, Any] = {
    "start": 0,
    "rows": 100,
    "sort": "departureDate asc",
    "fq": [],
}


class HALConnector:
    def __init__(self) -> None:
        self._client = httpx.AsyncClient(
            base_url=settings.hal_search_api_base,
            headers=_HEADERS,
            timeout=30.0,
            follow_redirects=True,
        )

    async def __aenter__(self) -> "HALConnector":
        return self

    async def __aexit__(self, *_: Any) -> None:
        await self._client.aclose()

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        resp = await self._client.post("", json=payload)
        resp.raise_for_status()
        return resp.json()

    async def fetch_all_cruises(self) -> list[Cruise]:
        """Pages through the full cruise inventory."""
        cruises: list[Cruise] = []
        start = 0
        rows = 100

        # Fetch from today up to 18 months out
        date_from = date.today().isoformat()
        date_to = (date.today() + timedelta(days=548)).isoformat()

        while True:
            payload = {
                **_DEFAULT_SEARCH_PAYLOAD,
                "start": start,
                "rows": rows,
                "fq": [f"departureDate:[{date_from}T00:00:00Z TO {date_to}T23:59:59Z]"],
            }
            data = await self._post(payload)
            docs = data.get("response", {}).get("docs", [])
            if not docs:
                break

            for doc in docs:
                try:
                    cruises.append(_parse_cruise(doc))
                except Exception:
                    log.warning("cruise_parse_error", voyage_code=doc.get("voyageCode"))

            total = data.get("response", {}).get("numFound", 0)
            start += rows
            log.info("cruises_fetched", count=len(cruises), total=total)
            if start >= total:
                break

        return cruises

    async def fetch_cruises_by_region(self, region: str) -> list[Cruise]:
        payload = {
            **_DEFAULT_SEARCH_PAYLOAD,
            "fq": [f'region:"{region}"'],
        }
        data = await self._post(payload)
        return [_parse_cruise(d) for d in data.get("response", {}).get("docs", [])]

    async def fetch_ships(self) -> list[Ship]:
        """Ships are returned as facets in the cruise search response."""
        payload = {**_DEFAULT_SEARCH_PAYLOAD, "rows": 0, "facet": True, "facet.field": ["shipName"]}
        data = await self._post(payload)
        ship_names = _extract_facet_values(data, "shipName")
        # Build minimal Ship objects; richer data comes from the site crawl
        return [Ship(id=_slugify(name), name=name, year_built=0, gross_tonnage=0,
                     guest_capacity=0, crew_count=0, decks=0, description="") for name in ship_names]

    async def fetch_ports(self) -> list[Port]:
        payload = {**_DEFAULT_SEARCH_PAYLOAD, "rows": 0, "facet": True, "facet.field": ["portCode", "portName"]}
        data = await self._post(payload)
        port_names = _extract_facet_values(data, "portName")
        port_codes = _extract_facet_values(data, "portCode")
        ports = []
        for code, name in zip(port_codes, port_names):
            ports.append(Port(code=code, name=name, country="", region=""))
        return ports


def _parse_cruise(doc: dict[str, Any]) -> Cruise:
    categories = [
        CabinCategory(
            code=c.get("categoryCode", ""),
            name=c.get("categoryName", ""),
            price_from_usd=float(c.get("priceFrom", 0)),
        )
        for c in doc.get("cabinCategories", [])
    ]

    itinerary = [
        Itinerary(
            day=i + 1,
            port_code=p.get("portCode", ""),
            port_name=p.get("portName", ""),
            arrival=p.get("arrivalTime"),
            departure=p.get("departureTime"),
            is_sea_day=p.get("portCode", "") == "SEA",
        )
        for i, p in enumerate(doc.get("itinerary", []))
    ]

    dep_date = _parse_date(doc.get("departureDate", ""))
    ret_date = _parse_date(doc.get("returnDate", ""))

    return Cruise(
        id=doc.get("id", doc.get("voyageCode", "")),
        voyage_code=doc.get("voyageCode", ""),
        name=doc.get("voyageName", ""),
        ship_id=_slugify(doc.get("shipName", "")),
        ship_name=doc.get("shipName", ""),
        departure_date=dep_date,
        return_date=ret_date,
        duration_nights=int(doc.get("duration", 0)),
        region=doc.get("region", ""),
        departure_port=doc.get("departurePortCode", ""),
        departure_port_name=doc.get("departurePortName", ""),
        destination_ports=doc.get("destinationPortCodes", []),
        itinerary=itinerary,
        cabin_categories=categories,
        price_from_usd=float(doc.get("priceFrom", 0)),
        original_price_usd=float(doc.get("originalPrice", 0)) or None,
        is_sale=bool(doc.get("isSale", False)),
        sale_label=doc.get("saleLabel", ""),
        description=doc.get("description", ""),
        highlights=doc.get("highlights", []),
        included_amenities=doc.get("includedAmenities", []),
        themes=doc.get("themes", []),
        image_url=doc.get("heroImageUrl", ""),
        booking_url=f"{settings.hal_site_base}/en/us/find-a-cruise/{doc.get('voyageCode', '')}",
        availability=doc.get("availability", "available"),
        raw=doc,
    )


def _parse_date(s: str) -> date:
    if not s:
        return date.today()
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        return date.today()


def _extract_facet_values(data: dict[str, Any], field: str) -> list[str]:
    facets = data.get("facet_counts", {}).get("facet_fields", {}).get(field, [])
    # Solr returns [value, count, value, count, ...]
    return [facets[i] for i in range(0, len(facets), 2) if isinstance(facets[i], str)]


def _slugify(s: str) -> str:
    return s.lower().replace(" ", "-").replace("'", "")
