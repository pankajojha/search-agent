"""Guest memory management — session state in DynamoDB, long-term via AgentCore memory."""

from datetime import datetime, timedelta
import json
import structlog
from shared.aws_clients import get_dynamodb
from shared.config import get_settings
from shared.models import GuestSession, GuestProfile, GuestPreferences

log = structlog.get_logger(__name__)
settings = get_settings()

_SESSION_TTL_HOURS = 4
_PROFILE_TTL_DAYS = 365


class MemoryManager:
    def __init__(self) -> None:
        db = get_dynamodb()
        self._sessions = db.Table(settings.dynamodb_sessions_table)
        self._guests = db.Table(settings.dynamodb_guests_table)

    # --- Session management ---

    def create_session(self, guest_id: str) -> GuestSession:
        now = datetime.utcnow()
        ttl = int((now + timedelta(hours=_SESSION_TTL_HOURS)).timestamp())
        session = GuestSession(guest_id=guest_id, started_at=now, last_active_at=now, ttl=ttl)
        self._sessions.put_item(Item={
            "session_id": session.session_id,
            "guest_id": guest_id,
            "started_at": now.isoformat(),
            "last_active_at": now.isoformat(),
            "ttl": ttl,
            "funnel_stage": "discovery",
            "conversation_turns": 0,
        })
        return session

    def get_session(self, session_id: str) -> GuestSession | None:
        resp = self._sessions.get_item(Key={"session_id": session_id})
        item = resp.get("Item")
        if not item:
            return None
        return GuestSession(**item)

    def update_session(self, session_id: str, updates: dict) -> None:
        now = datetime.utcnow()
        ttl = int((now + timedelta(hours=_SESSION_TTL_HOURS)).timestamp())
        updates["last_active_at"] = now.isoformat()
        updates["ttl"] = ttl

        expr = "SET " + ", ".join(f"#{k} = :{k}" for k in updates)
        names = {f"#{k}": k for k in updates}
        values = {f":{k}": v for k, v in updates.items()}

        self._sessions.update_item(
            Key={"session_id": session_id},
            UpdateExpression=expr,
            ExpressionAttributeNames=names,
            ExpressionAttributeValues=values,
        )

    # --- Guest profile management ---

    def get_or_create_guest(self, guest_id: str, mariner_id: str | None = None) -> GuestProfile:
        resp = self._guests.get_item(Key={"guest_id": guest_id})
        item = resp.get("Item")
        if item:
            prefs_raw = item.get("preferences", {})
            return GuestProfile(
                guest_id=item["guest_id"],
                mariner_id=item.get("mariner_id"),
                email=item.get("email"),
                is_mariner_society=item.get("is_mariner_society", False),
                mariner_tier=item.get("mariner_tier"),
                preferences=GuestPreferences(**prefs_raw) if isinstance(prefs_raw, dict) else GuestPreferences(),
                viewed_voyages=item.get("viewed_voyages", []),
                saved_voyages=item.get("saved_voyages", []),
                past_voyages=item.get("past_voyages", []),
            )
        profile = GuestProfile(guest_id=guest_id, mariner_id=mariner_id)
        self._save_guest(profile)
        return profile

    def update_guest_preferences(self, guest_id: str, prefs: dict) -> None:
        self._guests.update_item(
            Key={"guest_id": guest_id},
            UpdateExpression="SET preferences = :p, updated_at = :u",
            ExpressionAttributeValues={
                ":p": prefs,
                ":u": datetime.utcnow().isoformat(),
            },
        )

    def add_viewed_voyage(self, guest_id: str, voyage_id: str) -> None:
        try:
            self._guests.update_item(
                Key={"guest_id": guest_id},
                UpdateExpression="ADD viewed_voyages :v SET updated_at = :u",
                ExpressionAttributeValues={
                    ":v": {voyage_id},
                    ":u": datetime.utcnow().isoformat(),
                },
            )
        except Exception as exc:
            log.warning("add_viewed_voyage_error", error=str(exc))

    def store_conversation_turn(self, guest_id: str, role: str, content: str) -> None:
        """Append a conversation turn to the guest's long-term history."""
        turn = {"role": role, "content": content[:500], "ts": datetime.utcnow().isoformat()}
        try:
            self._guests.update_item(
                Key={"guest_id": guest_id},
                UpdateExpression="SET conversation_history = list_append(if_not_exists(conversation_history, :empty), :turn)",
                ExpressionAttributeValues={":turn": [turn], ":empty": []},
            )
        except Exception as exc:
            log.warning("conversation_store_error", error=str(exc))

    def _save_guest(self, profile: GuestProfile) -> None:
        self._guests.put_item(Item={
            "guest_id": profile.guest_id,
            "mariner_id": profile.mariner_id,
            "email": profile.email,
            "is_mariner_society": profile.is_mariner_society,
            "mariner_tier": profile.mariner_tier,
            "preferences": profile.preferences.model_dump(),
            "viewed_voyages": list(profile.viewed_voyages),
            "saved_voyages": list(profile.saved_voyages),
            "past_voyages": list(profile.past_voyages),
            "conversation_history": [],
            "created_at": profile.created_at.isoformat(),
            "updated_at": profile.updated_at.isoformat(),
        })
