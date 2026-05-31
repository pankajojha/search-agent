"""Behavioral tracking API — collect guest interaction events."""

from fastapi import APIRouter
from pydantic import BaseModel

from services.behavioral.event_tracker import EventTracker
from services.agent.memory_manager import MemoryManager
from shared.models import EventType

router = APIRouter(prefix="/behavioral", tags=["behavioral"])

_tracker = EventTracker()
_memory = MemoryManager()


class TrackEventRequest(BaseModel):
    event_type: EventType
    session_id: str
    guest_id: str
    mariner_id: str | None = None
    page_url: str = ""
    funnel_stage: str = "discovery"
    properties: dict = {}


class LeadCaptureRequest(BaseModel):
    session_id: str
    guest_id: str
    email: str | None = None
    phone: str | None = None
    mariner_id: str | None = None
    voyage_id: str | None = None
    voyage_name: str | None = None
    page_url: str = ""
    source: str = "agent"  # agent, search, pdp, compare


@router.post("/event")
async def track_event(body: TrackEventRequest) -> dict:
    event_id = _tracker.track(
        event_type=body.event_type,
        session_id=body.session_id,
        guest_id=body.guest_id,
        mariner_id=body.mariner_id,
        page_url=body.page_url,
        funnel_stage=body.funnel_stage,
        properties=body.properties,
    )

    # Update voyage view history on guest profile
    if body.event_type == EventType.CRUISE_VIEW and body.properties.get("voyage_id"):
        _memory.add_viewed_voyage(body.guest_id, body.properties["voyage_id"])

    return {"event_id": event_id, "status": "ok"}


@router.post("/lead")
async def capture_lead(body: LeadCaptureRequest) -> dict:
    """Capture guest contact info — works for anonymous and logged-in guests."""
    event_id = _tracker.track(
        event_type=EventType.LEAD_CAPTURE,
        session_id=body.session_id,
        guest_id=body.guest_id,
        mariner_id=body.mariner_id,
        page_url=body.page_url,
        properties={
            "email": body.email,
            "phone": body.phone,
            "voyage_id": body.voyage_id,
            "voyage_name": body.voyage_name,
            "source": body.source,
        },
    )
    # Update guest profile with contact info
    if body.email or body.mariner_id:
        db_update: dict = {}
        if body.email:
            db_update["email"] = body.email
        if body.mariner_id:
            db_update["mariner_id"] = body.mariner_id
        # Store directly in guest record
        try:
            db = _memory._guests
            db.update_item(
                Key={"guest_id": body.guest_id},
                UpdateExpression="SET " + ", ".join(f"#{k} = :{k}" for k in db_update),
                ExpressionAttributeNames={f"#{k}": k for k in db_update},
                ExpressionAttributeValues={f":{k}": v for k, v in db_update.items()},
            )
        except Exception:
            pass

    return {"event_id": event_id, "status": "ok"}
