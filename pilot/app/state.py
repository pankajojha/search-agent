from typing import Dict, List

from app.models import BehaviorEvent, ChatTurn, ProductDocument


class RuntimeState:
    def __init__(self) -> None:
        self.products: Dict[str, ProductDocument] = {}
        self.crawl_pages: Dict[str, ProductDocument] = {}
        self.behavior_events: List[BehaviorEvent] = []
        self.memory: Dict[str, List[ChatTurn]] = {}


state = RuntimeState()
