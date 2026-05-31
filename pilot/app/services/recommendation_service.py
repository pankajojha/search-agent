from typing import List

from app.models import ProductDocument, SearchRequest, SearchResult
from app.services.behavior_service import BehaviorService
from app.services.search_service import SearchService


class RecommendationService:
    def __init__(self) -> None:
        self.behavior = BehaviorService()
        self.search = SearchService()

    def recommend(self, docs: List[ProductDocument], guest_or_session: str) -> List[SearchResult]:
        if not guest_or_session:
            return []

        preference_map = self.behavior.summarize_preferences([], guest_or_session)
        query = " ".join(preference_map.keys()) if preference_map else "popular cruise ship excursion"
        req = SearchRequest(query=query, limit=5)
        return self.search.search(req, docs).results
