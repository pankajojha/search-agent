from fastapi import APIRouter

from app.models import ConversationRequest, ConversationResponse, SearchRequest
from app.services.memory_service import MemoryService
from app.services.search_service import SearchService
from app.state import state

router = APIRouter(prefix="/conversation", tags=["conversation"])
memory_service = MemoryService()
search_service = SearchService()


@router.post("/chat", response_model=ConversationResponse)
def chat(request: ConversationRequest) -> ConversationResponse:
    key = request.guest_id or request.session_id
    memory_service.append_turn(state.memory, key, "guest", request.message)

    docs = list(state.products.values()) + list(state.crawl_pages.values())
    search = search_service.search(SearchRequest(query=request.message, limit=3), docs)
    memory_summary = memory_service.summarize(state.memory, key)

    recommendation_lines = [f"{r.title} ({r.product_type.value})" for r in search.results]
    if recommendation_lines:
        reply = "Based on what you asked, here are relevant options: " + "; ".join(recommendation_lines)
    else:
        reply = "I did not find matching cruises yet. Try destination, ship, or date preferences."

    memory_service.append_turn(state.memory, key, "assistant", reply)

    return ConversationResponse(
        reply=reply,
        memory_summary=memory_summary,
        recommendations=search.results,
    )
