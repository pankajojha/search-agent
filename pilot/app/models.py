from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ProductType(str, Enum):
    cruise = "cruise"
    ship = "ship"
    excursion = "excursion"
    port = "port"
    page = "page"


class ProductDocument(BaseModel):
    id: str
    product_type: ProductType
    title: str
    description: str = ""
    tags: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class SearchRequest(BaseModel):
    query: str
    product_types: Optional[List[ProductType]] = None
    limit: int = 10
    guest_id: Optional[str] = None
    session_id: Optional[str] = None


class SearchResult(BaseModel):
    id: str
    product_type: ProductType
    title: str
    description: str
    score: float
    reason: str


class SearchResponse(BaseModel):
    query: str
    total: int
    results: List[SearchResult]


class BehaviorEvent(BaseModel):
    guest_id: Optional[str] = None
    session_id: str
    event_type: str
    product_id: Optional[str] = None
    payload: Dict[str, Any] = Field(default_factory=dict)


class ChatTurn(BaseModel):
    role: str
    content: str


class ConversationRequest(BaseModel):
    message: str
    guest_id: Optional[str] = None
    session_id: str


class ConversationResponse(BaseModel):
    reply: str
    memory_summary: str
    recommendations: List[SearchResult] = Field(default_factory=list)
