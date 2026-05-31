from fastapi import APIRouter

from app.models import SearchRequest, SearchResponse
from app.services.search_service import SearchService
from app.state import state

router = APIRouter(prefix="/search", tags=["search"])
service = SearchService()


@router.post("", response_model=SearchResponse)
def search_products(request: SearchRequest) -> SearchResponse:
    docs = list(state.products.values()) + list(state.crawl_pages.values())
    return service.search(request, docs)
