"""Agent chat API — conversational cruise concierge with memory."""

from fastapi import APIRouter
from pydantic import BaseModel

from services.agent.bedrock_agent import CruiseAgent
from services.agent.memory_manager import MemoryManager
from services.behavioral.event_tracker import EventTracker
from shared.models import EventType

router = APIRouter(prefix="/agent", tags=["agent"])

_agent = CruiseAgent()
_memory = MemoryManager()
_tracker = EventTracker()


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None
    guest_id: str | None = None
    mariner_id: str | None = None
    funnel_stage: str = "discovery"
    page_context: str | None = None
    # Full conversation history (when not using AgentCore memory)
    conversation_history: list[dict] = []


class ChatResponse(BaseModel):
    response: str
    session_id: str
    guest_id: str
    funnel_stage: str


@router.post("/chat", response_model=ChatResponse)
async def chat(body: ChatRequest) -> ChatResponse:
    # Resolve or create guest/session
    guest_id = body.guest_id or _generate_anon_id()
    guest = _memory.get_or_create_guest(guest_id, body.mariner_id)

    if body.session_id:
        session = _memory.get_session(body.session_id)
        if not session:
            session = _memory.create_session(guest_id)
    else:
        session = _memory.create_session(guest_id)

    # Invoke agent
    result = _agent.chat(
        message=body.message,
        session_id=session.session_id,
        guest_id=guest_id,
        funnel_stage=body.funnel_stage,
        page_context=body.page_context,
    )

    # Persist turn to long-term memory
    _memory.store_conversation_turn(guest_id, "user", body.message)
    _memory.store_conversation_turn(guest_id, "assistant", result["response"])

    # Update session
    _memory.update_session(session.session_id, {
        "funnel_stage": body.funnel_stage,
        "page_context": body.page_context or "",
        "conversation_turns": (session.conversation_turns or 0) + 1,
    })

    _tracker.track(
        event_type=EventType.AGENT_QUERY,
        session_id=session.session_id,
        guest_id=guest_id,
        mariner_id=body.mariner_id,
        funnel_stage=body.funnel_stage,
        properties={"query": body.message[:200]},
    )

    return ChatResponse(
        response=result["response"],
        session_id=session.session_id,
        guest_id=guest_id,
        funnel_stage=body.funnel_stage,
    )


@router.get("/session/{session_id}")
async def get_session(session_id: str) -> dict:
    session = _memory.get_session(session_id)
    if not session:
        return {"error": "Session not found"}
    return session.model_dump()


def _generate_anon_id() -> str:
    import uuid
    return f"anon-{uuid.uuid4()}"
