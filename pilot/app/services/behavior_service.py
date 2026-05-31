from collections import Counter, defaultdict
from typing import Dict, List

from app.models import BehaviorEvent


class BehaviorService:
    def summarize_preferences(self, events: List[BehaviorEvent], guest_or_session: str) -> Dict[str, int]:
        counter: Counter[str] = Counter()
        for e in events:
            if e.guest_id == guest_or_session or e.session_id == guest_or_session:
                for token in e.payload.get("interests", []):
                    counter[token.lower()] += 1
                if e.product_id:
                    counter[e.product_id.lower()] += 1
        return dict(counter.most_common(10))

    def recommendation_metrics(self, events: List[BehaviorEvent]) -> Dict[str, float]:
        impression_by_session = defaultdict(int)
        click_by_session = defaultdict(int)
        booking_by_session = defaultdict(int)

        for e in events:
            if e.event_type == "recommendation_impression":
                impression_by_session[e.session_id] += 1
            elif e.event_type == "recommendation_click":
                click_by_session[e.session_id] += 1
            elif e.event_type == "booking_started":
                booking_by_session[e.session_id] += 1

        total_impressions = sum(impression_by_session.values())
        total_clicks = sum(click_by_session.values())
        total_booking_starts = sum(booking_by_session.values())

        ctr = (total_clicks / total_impressions) if total_impressions else 0.0
        assist_rate = (total_booking_starts / total_clicks) if total_clicks else 0.0

        return {
            "recommendation_ctr": round(ctr, 4),
            "recommendation_booking_assist_rate": round(assist_rate, 4),
            "total_impressions": float(total_impressions),
            "total_clicks": float(total_clicks),
            "total_booking_starts": float(total_booking_starts),
        }
