"""Search API routes — keyword, vector, and hybrid cruise search."""

from fastapi import APIRouter, Query, Depends
from pydantic import BaseModel

from services.search.search_service import search_cruises, search_all, SearchFilters, SearchResponse
from services.behavioral.event_tracker import EventTracker
from shared.models import EventType

router = APIRouter(prefix="/search", tags=["search"])


class CruiseSearchRequest(BaseModel):
    query: str = ""
    regions: list[str] = []
    ships: list[str] = []
    themes: list[str] = []
    date_from: str | None = None
    date_to: str | None = None
    duration_min: int | None = None
    duration_max: int | None = None
    price_min: float | None = None
    price_max: float | None = None
    on_sale_only: bool = False
    page: int = 0
    page_size: int = 20
    knn_weight: float = 0.6


@router.post("/cruises")
async def search_cruises_endpoint(
    body: CruiseSearchRequest,
    session_id: str = Query(...),
    guest_id: str = Query(...),
) -> dict:
    filters = SearchFilters(
        regions=body.regions,
        ships=body.ships,
        themes=body.themes,
        date_from=body.date_from,
        date_to=body.date_to,
        duration_min=body.duration_min,
        duration_max=body.duration_max,
        price_min=body.price_min,
        price_max=body.price_max,
        on_sale_only=body.on_sale_only,
    )
    result = search_cruises(
        query=body.query,
        filters=filters,
        page=body.page,
        page_size=body.page_size,
        knn_weight=body.knn_weight,
    )

    EventTracker().track(
        event_type=EventType.SEARCH,
        session_id=session_id,
        guest_id=guest_id,
        properties={"query": body.query, "filters": filters.__dict__, "total": result.total},
    )

    return {
        "query": result.query,
        "total": result.total,
        "page": result.page,
        "page_size": result.page_size,
        "results": [
            {
                "id": r.id,
                "score": r.score,
                "type": r.result_type,
                **{k: v for k, v in r.doc.items() if k != "embedding"},
            }
            for r in result.results
        ],
        "facets": result.facets,
    }


@router.get("/global")
async def global_search(
    q: str = Query(..., description="Search query"),
    session_id: str = Query(...),
    guest_id: str = Query(...),
    page_size: int = Query(10, le=30),
) -> dict:
    result = search_all(query=q, page_size=page_size)
    return {
        "query": result.query,
        "total": result.total,
        "results": [
            {"id": r.id, "type": r.result_type, **{k: v for k, v in r.doc.items() if k != "embedding"}}
            for r in result.results
        ],
    }
