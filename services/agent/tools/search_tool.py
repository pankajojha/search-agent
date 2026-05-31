"""Agent tools that wrap search services — callable by Bedrock AgentCore."""

from services.search.search_service import search_cruises, search_all, SearchFilters


def tool_search_cruises(
    query: str = "",
    regions: list[str] | None = None,
    ships: list[str] | None = None,
    themes: list[str] | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    duration_min: int | None = None,
    duration_max: int | None = None,
    price_max: float | None = None,
    on_sale_only: bool = False,
    page_size: int = 5,
) -> dict:
    """Search Holland America cruises by natural language query and optional filters."""
    filters = SearchFilters(
        regions=regions or [],
        ships=ships or [],
        themes=themes or [],
        date_from=date_from,
        date_to=date_to,
        duration_min=duration_min,
        duration_max=duration_max,
        price_max=price_max,
        on_sale_only=on_sale_only,
    )
    resp = search_cruises(query=query, filters=filters, page_size=page_size)
    return {
        "total": resp.total,
        "results": [
            {
                "id": r.id,
                "name": r.doc.get("name"),
                "ship": r.doc.get("ship_name"),
                "region": r.doc.get("region"),
                "departure_date": r.doc.get("departure_date"),
                "duration_nights": r.doc.get("duration_nights"),
                "price_from_usd": r.doc.get("price_from_usd"),
                "is_sale": r.doc.get("is_sale"),
                "highlights": r.doc.get("highlights", [])[:3],
                "themes": r.doc.get("themes", []),
                "booking_url": r.doc.get("booking_url"),
                "image_url": r.doc.get("image_url"),
            }
            for r in resp.results
        ],
        "facets": {
            "regions": [b["key"] for b in resp.facets.get("regions", {}).get("buckets", [])[:8]],
            "ships": [b["key"] for b in resp.facets.get("ships", {}).get("buckets", [])[:8]],
            "themes": [b["key"] for b in resp.facets.get("themes", {}).get("buckets", [])[:8]],
        },
    }


def tool_search_global(query: str, page_size: int = 5) -> dict:
    """Search across all HAL content: cruises, ships, ports, excursions, and site pages."""
    resp = search_all(query=query, page_size=page_size)
    return {
        "total": resp.total,
        "results": [
            {
                "type": r.result_type,
                "id": r.id,
                "name": r.doc.get("name") or r.doc.get("title"),
                "summary": (r.doc.get("description") or r.doc.get("body_text") or "")[:200],
                "url": r.doc.get("booking_url") or r.doc.get("url"),
            }
            for r in resp.results
        ],
    }


# Tool schema definitions for Bedrock AgentCore
TOOL_SPECS = [
    {
        "toolSpec": {
            "name": "search_cruises",
            "description": "Search Holland America cruise inventory. Use for cruise discovery, comparison, and filtering by region, date, ship, theme, or price.",
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Natural language search query"},
                        "regions": {"type": "array", "items": {"type": "string"}, "description": "Filter by region: caribbean, alaska, europe, mexico, pacific-coast, etc."},
                        "ships": {"type": "array", "items": {"type": "string"}, "description": "Filter by ship names"},
                        "themes": {"type": "array", "items": {"type": "string"}, "description": "Filter by theme: culinary, adventure, family, music, art, etc."},
                        "date_from": {"type": "string", "description": "Earliest departure date (YYYY-MM-DD)"},
                        "date_to": {"type": "string", "description": "Latest departure date (YYYY-MM-DD)"},
                        "duration_min": {"type": "integer", "description": "Minimum cruise duration in nights"},
                        "duration_max": {"type": "integer", "description": "Maximum cruise duration in nights"},
                        "price_max": {"type": "number", "description": "Maximum price per person in USD"},
                        "on_sale_only": {"type": "boolean", "description": "Show only sale/promotional cruises"},
                        "page_size": {"type": "integer", "description": "Number of results (default 5, max 20)"},
                    },
                }
            },
        }
    },
    {
        "toolSpec": {
            "name": "search_global",
            "description": "Search all HAL content including site pages, ship info, ports, and excursions. Use for general questions not specific to cruise booking.",
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Search query"},
                        "page_size": {"type": "integer"},
                    },
                    "required": ["query"],
                }
            },
        }
    },
]
