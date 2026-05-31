from typing import List

from app.models import ChatTurn


class MemoryService:
    def append_turn(self, memory_store: dict[str, List[ChatTurn]], key: str, role: str, content: str) -> None:
        memory_store.setdefault(key, []).append(ChatTurn(role=role, content=content))
        if len(memory_store[key]) > 20:
            memory_store[key] = memory_store[key][-20:]

    def summarize(self, memory_store: dict[str, List[ChatTurn]], key: str) -> str:
        turns = memory_store.get(key, [])
        if not turns:
            return "No prior conversation context."

        # Keep summary deterministic and simple for local bootstrap.
        snippets = [f"{t.role}: {t.content}" for t in turns[-6:]]
        summary = " | ".join(snippets)
        return summary[:900]
