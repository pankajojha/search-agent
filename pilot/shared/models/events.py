from datetime import datetime
from enum import StrEnum
from typing import Any
from pydantic import BaseModel, Field


class EventType(StrEnum):
    PAGE_VIEW = "page_view"
    SEARCH = "search"
    CRUISE_VIEW = "cruise_view"
    CRUISE_COMPARE = "cruise_compare"
    CRUISE_SAVE = "cruise_save"
    CRUISE_REMOVE_SAVE = "cruise_remove_save"
    EXCURSION_VIEW = "excursion_view"
    EXCURSION_ADD = "excursion_add"
    CABIN_SELECT = "cabin_select"
    FILTER_APPLY = "filter_apply"
    SORT_CHANGE = "sort_change"
    AGENT_QUERY = "agent_query"
    AGENT_RECOMMENDATION_CLICK = "agent_recommendation_click"
    BOOKING_START = "booking_start"
    BOOKING_ABANDON = "booking_abandon"
    BOOKING_COMPLETE = "booking_complete"
    LEAD_CAPTURE = "lead_capture"


class BehavioralEvent(BaseModel):
    event_id: str
    event_type: EventType
    session_id: str
    guest_id: str
    mariner_id: str | None = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    page_url: str = ""
    funnel_stage: str = "discovery"
    # Event-specific payload
    properties: dict[str, Any] = {}
