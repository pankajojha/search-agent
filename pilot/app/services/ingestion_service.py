import json
from pathlib import Path
from typing import List

import httpx

from app.config import settings
from app.models import ProductDocument


class IngestionService:
    def __init__(self, data_file: str = "data/sample_products.json") -> None:
        self.data_file = Path(data_file)

    def ingest_local_products(self) -> List[ProductDocument]:
        if not self.data_file.exists():
            return []

        payload = json.loads(self.data_file.read_text(encoding="utf-8"))
        return [ProductDocument(**doc) for doc in payload]

    async def ingest_external_cruises(self) -> List[ProductDocument]:
        if not settings.enable_external_ingest:
            return []

        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get(settings.hal_cruise_api_url)
            response.raise_for_status()
            data = response.json()

        documents: List[ProductDocument] = []
        for idx, item in enumerate(data if isinstance(data, list) else []):
            title = item.get("title") or item.get("name") or f"Cruise {idx + 1}"
            documents.append(
                ProductDocument(
                    id=str(item.get("id") or f"hal-{idx}"),
                    product_type="cruise",
                    title=title,
                    description=item.get("description") or "",
                    tags=item.get("tags") or [],
                    metadata=item,
                )
            )
        return documents
