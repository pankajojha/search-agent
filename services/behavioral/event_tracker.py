"""Behavioral event tracking — captures guest interactions for lead gen and ML."""

import json
import uuid
from datetime import datetime
import structlog

from shared.aws_clients import get_kinesis, get_dynamodb
from shared.config import get_settings
from shared.models import BehavioralEvent, EventType

log = structlog.get_logger(__name__)
settings = get_settings()


class EventTracker:
    def __init__(self) -> None:
        self._kinesis = get_kinesis()
        db = get_dynamodb()
        self._leads = db.Table(settings.dynamodb_leads_table)

    def track(
        self,
        event_type: EventType,
        session_id: str,
        guest_id: str,
        properties: dict | None = None,
        mariner_id: str | None = None,
        page_url: str = "",
        funnel_stage: str = "discovery",
    ) -> str:
        event = BehavioralEvent(
            event_id=str(uuid.uuid4()),
            event_type=event_type,
            session_id=session_id,
            guest_id=guest_id,
            mariner_id=mariner_id,
            timestamp=datetime.utcnow(),
            page_url=page_url,
            funnel_stage=funnel_stage,
            properties=properties or {},
        )
        self._publish_to_kinesis(event)

        # Capture leads on high-intent events
        if event_type in {
            EventType.BOOKING_START,
            EventType.CRUISE_SAVE,
            EventType.LEAD_CAPTURE,
        }:
            self._capture_lead(event)

        return event.event_id

    def _publish_to_kinesis(self, event: BehavioralEvent) -> None:
        try:
            self._kinesis.put_record(
                StreamName=settings.kinesis_behavioral_stream,
                Data=event.model_dump_json().encode(),
                PartitionKey=event.session_id,
            )
        except Exception as exc:
            # Non-fatal — log and continue
            log.warning("kinesis_publish_error", event_type=event.event_type, error=str(exc))

    def _capture_lead(self, event: BehavioralEvent) -> None:
        """Persist lead data to DynamoDB for CRM integration."""
        try:
            self._leads.put_item(Item={
                "lead_id": event.event_id,
                "guest_id": event.guest_id,
                "session_id": event.session_id,
                "mariner_id": event.mariner_id,
                "event_type": event.event_type,
                "funnel_stage": event.funnel_stage,
                "voyage_id": event.properties.get("voyage_id"),
                "voyage_name": event.properties.get("voyage_name"),
                "price": event.properties.get("price"),
                "timestamp": event.timestamp.isoformat(),
                "page_url": event.page_url,
            })
        except Exception as exc:
            log.warning("lead_capture_error", error=str(exc))
