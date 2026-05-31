from datetime import datetime
from uuid import uuid4
from pydantic import BaseModel, Field


class GuestPreferences(BaseModel):
    preferred_regions: list[str] = []
    preferred_themes: list[str] = []
    preferred_cabin_types: list[str] = []
    budget_min_usd: float | None = None
    budget_max_usd: float | None = None
    preferred_duration_min: int | None = None
    preferred_duration_max: int | None = None
    party_size: int = 2
    has_children: bool = False
    children_ages: list[int] = []
    accessibility_needs: list[str] = []


class GuestProfile(BaseModel):
    guest_id: str = Field(default_factory=lambda: str(uuid4()))
    mariner_id: str | None = None
    email: str | None = None
    is_mariner_society: bool = False
    mariner_tier: str | None = None
    preferences: GuestPreferences = Field(default_factory=GuestPreferences)
    viewed_voyages: list[str] = []
    saved_voyages: list[str] = []
    past_voyages: list[str] = []
    conversation_history: list[dict] = []
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class GuestSession(BaseModel):
    session_id: str = Field(default_factory=lambda: str(uuid4()))
    guest_id: str
    agent_session_id: str | None = None
    started_at: datetime = Field(default_factory=datetime.utcnow)
    last_active_at: datetime = Field(default_factory=datetime.utcnow)
    ttl: int = Field(default=0)
    page_context: str | None = None
    funnel_stage: str = "discovery"
    conversation_turns: int = 0
