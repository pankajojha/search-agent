from collections import Counter
from typing import Iterable, List

from rapidfuzz.fuzz import token_set_ratio

from app.models import ProductDocument, SearchRequest, SearchResponse, SearchResult


class SearchService:
    @staticmethod
    def _tokenize(text: str) -> List[str]:
        return [t.strip().lower() for t in text.split() if t.strip()]

    def _score(self, query: str, doc: ProductDocument) -> float:
        haystack = f"{doc.title} {doc.description} {' '.join(doc.tags)}"
        fuzzy = token_set_ratio(query, haystack) / 100

        q_tokens = Counter(self._tokenize(query))
        d_tokens = Counter(self._tokenize(haystack))
        overlap = sum((q_tokens & d_tokens).values()) / max(sum(q_tokens.values()), 1)

        return 0.7 * fuzzy + 0.3 * overlap

    def search(self, request: SearchRequest, docs: Iterable[ProductDocument]) -> SearchResponse:
        candidates = list(docs)
        if request.product_types:
            allowed = {p.value for p in request.product_types}
            candidates = [d for d in candidates if d.product_type.value in allowed]

        ranked = sorted(
            (
                SearchResult(
                    id=doc.id,
                    product_type=doc.product_type,
                    title=doc.title,
                    description=doc.description,
                    score=round(self._score(request.query, doc), 4),
                    reason="text+fuzzy-match",
                )
                for doc in candidates
            ),
            key=lambda x: x.score,
            reverse=True,
        )

        top = ranked[: max(request.limit, 1)]
        return SearchResponse(query=request.query, total=len(top), results=top)
