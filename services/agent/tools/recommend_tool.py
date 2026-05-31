"""Recommendation tool — wraps Personalize + behavioral signals."""

import structlog
from shared.aws_clients import get_personalize_runtime
from shared.config import get_settings
from services.search.search_service import search_cruises, SearchFilters

log = structlog.get_logger(__name__)
settings = get_settings()


def tool_get_recommendations(
    guest_id: str,
    context_voyage_id: str | None = None,
    num_results: int = 5,
) -> dict:
    """Get personalized cruise recommendations for a guest."""
    if settings.personalize_campaign_arn:
        return _from_personalize(guest_id, context_voyage_id, num_results)
    # Fallback: return popular/on-sale cruises
    return _fallback_recommendations(num_results)


def _from_personalize(guest_id: str, item_id: str | None, num_results: int) -> dict:
    client = get_personalize_runtime()
    try:
        kwargs: dict = {
            "campaignArn": settings.personalize_campaign_arn,
            "userId": guest_id,
            "numResults": num_results,
        }
        if item_id:
            kwargs["context"] = {"ITEM_ID": item_id}

        resp = client.get_recommendations(**kwargs)
        item_ids = [r["itemId"] for r in resp.get("itemList", [])]
        return {"source": "personalize", "cruise_ids": item_ids}
    except Exception as exc:
        log.warning("personalize_error", error=str(exc))
        return _fallback_recommendations(num_results)


def _fallback_recommendations(num_results: int) -> dict:
    resp = search_cruises(
        query="popular cruise deals",
        filters=SearchFilters(on_sale_only=False),
        page_size=num_results,
    )
    return {
        "source": "fallback",
        "results": [
            {
                "id": r.id,
                "name": r.doc.get("name"),
                "ship": r.doc.get("ship_name"),
                "price_from_usd": r.doc.get("price_from_usd"),
                "region": r.doc.get("region"),
                "booking_url": r.doc.get("booking_url"),
            }
            for r in resp.results
        ],
    }


TOOL_SPEC = {
    "toolSpec": {
        "name": "get_recommendations",
        "description": "Get personalized cruise recommendations based on the guest's history and preferences.",
        "inputSchema": {
            "json": {
                "type": "object",
                "properties": {
                    "guest_id": {"type": "string"},
                    "context_voyage_id": {"type": "string", "description": "Currently viewed cruise ID for item-to-item recommendations"},
                    "num_results": {"type": "integer", "default": 5},
                },
                "required": ["guest_id"],
            }
        },
    }
}
