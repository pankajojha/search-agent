from fastapi import APIRouter

from app.models import BehaviorEvent
from app.services.behavior_service import BehaviorService
from app.state import state

router = APIRouter(prefix="/behavior", tags=["behavior"])
behavior_service = BehaviorService()


@router.post("/event")
def collect_behavior(event: BehaviorEvent) -> dict:
    state.behavior_events.append(event)
    return {"status": "ok", "stored_events": len(state.behavior_events)}


@router.get("/recommendation-metrics")
def recommendation_metrics() -> dict:
    return behavior_service.recommendation_metrics(state.behavior_events)
