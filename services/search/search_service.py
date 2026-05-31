"""Hybrid search: combines BM25 keyword relevance with k-NN vector similarity."""

from dataclasses import dataclass, field
from typing import Any
import structlog

from services.indexing.opensearch_client import get_opensearch_client
from services.indexing.embeddings import embed_single
from shared.config import get_settings

log = structlog.get_logger(__name__)
settings = get_settings()


@dataclass
class SearchFilters:
    regions: list[str] = field(default_factory=list)
    ships: list[str] = field(default_factory=list)
    themes: list[str] = field(default_factory=list)
    departure_ports: list[str] = field(default_factory=list)
    date_from: str | None = None          # ISO date YYYY-MM-DD
    date_to: str | None = None
    duration_min: int | None = None
    duration_max: int | None = None
    price_min: float | None = None
    price_max: float | None = None
    on_sale_only: bool = False
    availability: list[str] = field(default_factory=list)


@dataclass
class SearchResult:
    id: str
    score: float
    doc: dict[str, Any]
    result_type: str  # cruise, ship, excursion, port, content


@dataclass
class SearchResponse:
    query: str
    results: list[SearchResult]
    total: int
    facets: dict[str, Any]
    page: int
    page_size: int


def search_cruises(
    query: str,
    filters: SearchFilters | None = None,
    page: int = 0,
    page_size: int = 20,
    knn_weight: float = 0.6,
) -> SearchResponse:
    """Hybrid search over cruise index. knn_weight controls semantic vs keyword balance."""
    client = get_opensearch_client()
    filters = filters or SearchFilters()

    embedding = embed_single(query) if query else None
    filter_clauses = _build_filter_clauses(filters)

    if embedding and query:
        # Hybrid: bool + knn with score combination
        body = {
            "size": page_size,
            "from": page * page_size,
            "query": {
                "bool": {
                    "should": [
                        {
                            "multi_match": {
                                "query": query,
                                "fields": ["name^3", "ship_name^2", "description", "highlights", "themes"],
                                "type": "best_fields",
                                "boost": 1 - knn_weight,
                            }
                        },
                        {
                            "knn": {
                                "embedding": {
                                    "vector": embedding,
                                    "k": page_size * 2,
                                    "boost": knn_weight,
                                }
                            }
                        },
                    ],
                    "filter": filter_clauses,
                    "minimum_should_match": 1,
                }
            },
            "aggs": _cruise_aggs(),
            "_source": {"excludes": ["embedding"]},
            "highlight": {
                "fields": {"description": {}, "highlights": {}},
                "number_of_fragments": 2,
                "fragment_size": 150,
            },
        }
    else:
        body = {
            "size": page_size,
            "from": page * page_size,
            "query": {"bool": {"must": [{"match_all": {}}], "filter": filter_clauses}},
            "aggs": _cruise_aggs(),
            "_source": {"excludes": ["embedding"]},
            "sort": [{"departure_date": "asc"}],
        }

    resp = client.search(index=settings.opensearch_cruise_index, body=body)
    return _parse_response(resp, query, page, page_size, "cruise")


def search_all(
    query: str,
    page: int = 0,
    page_size: int = 10,
) -> SearchResponse:
    """Global search across all content indexes."""
    client = get_opensearch_client()
    embedding = embed_single(query) if query else None

    indexes = ",".join([
        settings.opensearch_cruise_index,
        settings.opensearch_ship_index,
        settings.opensearch_excursion_index,
        settings.opensearch_port_index,
        settings.opensearch_content_index,
    ])

    knn_queries: list[dict] = []
    if embedding:
        knn_queries = [{"knn": {"embedding": {"vector": embedding, "k": 20}}}]

    body = {
        "size": page_size,
        "from": page * page_size,
        "query": {
            "bool": {
                "should": [
                    {
                        "multi_match": {
                            "query": query,
                            "fields": ["name^3", "title^3", "description", "body_text", "highlights"],
                        }
                    },
                    *knn_queries,
                ],
                "minimum_should_match": 1,
            }
        },
        "_source": {"excludes": ["embedding"]},
    }

    resp = client.search(index=indexes, body=body)
    return _parse_response(resp, query, page, page_size, "mixed")


def _build_filter_clauses(f: SearchFilters) -> list[dict]:
    clauses: list[dict] = []

    if f.regions:
        clauses.append({"terms": {"region": f.regions}})
    if f.ships:
        clauses.append({"terms": {"ship_name": f.ships}})
    if f.themes:
        clauses.append({"terms": {"themes": f.themes}})
    if f.departure_ports:
        clauses.append({"terms": {"departure_port": f.departure_ports}})
    if f.date_from or f.date_to:
        date_range: dict[str, Any] = {}
        if f.date_from:
            date_range["gte"] = f.date_from
        if f.date_to:
            date_range["lte"] = f.date_to
        clauses.append({"range": {"departure_date": date_range}})
    if f.duration_min is not None or f.duration_max is not None:
        dur: dict[str, Any] = {}
        if f.duration_min:
            dur["gte"] = f.duration_min
        if f.duration_max:
            dur["lte"] = f.duration_max
        clauses.append({"range": {"duration_nights": dur}})
    if f.price_min is not None or f.price_max is not None:
        price: dict[str, Any] = {}
        if f.price_min:
            price["gte"] = f.price_min
        if f.price_max:
            price["lte"] = f.price_max
        clauses.append({"range": {"price_from_usd": price}})
    if f.on_sale_only:
        clauses.append({"term": {"is_sale": True}})
    if f.availability:
        clauses.append({"terms": {"availability": f.availability}})

    return clauses


def _cruise_aggs() -> dict:
    return {
        "regions": {"terms": {"field": "region", "size": 20}},
        "ships": {"terms": {"field": "ship_name", "size": 30}},
        "themes": {"terms": {"field": "themes", "size": 20}},
        "price_stats": {"stats": {"field": "price_from_usd"}},
        "duration_stats": {"stats": {"field": "duration_nights"}},
        "availability": {"terms": {"field": "availability"}},
        "departure_months": {
            "date_histogram": {"field": "departure_date", "calendar_interval": "month"}
        },
    }


def _parse_response(
    resp: dict,
    query: str,
    page: int,
    page_size: int,
    result_type: str,
) -> SearchResponse:
    hits = resp.get("hits", {})
    results = [
        SearchResult(
            id=h["_id"],
            score=h.get("_score") or 0.0,
            doc={**h["_source"], "_highlight": h.get("highlight", {})},
            result_type=h.get("_index", result_type).replace("hal-", "").rstrip("s"),
        )
        for h in hits.get("hits", [])
    ]
    return SearchResponse(
        query=query,
        results=results,
        total=hits.get("total", {}).get("value", 0),
        facets=resp.get("aggregations", {}),
        page=page,
        page_size=page_size,
    )
