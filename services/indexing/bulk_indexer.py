"""Bulk indexes products into OpenSearch with embeddings."""

import asyncio
from datetime import datetime
from typing import Any
import structlog
from opensearchpy.helpers import bulk

from services.indexing.opensearch_client import get_opensearch_client
from services.indexing.embeddings import embed_texts_async
from services.ingestion.transformer import (
    cruise_to_embed_text, cruise_to_opensearch_doc,
    ship_to_embed_text, ship_to_opensearch_doc,
    excursion_to_embed_text, excursion_to_opensearch_doc,
    port_to_embed_text, port_to_opensearch_doc,
    crawled_page_to_embed_text,
)
from shared.config import get_settings
from shared.models import Cruise, Ship, Excursion, Port
from services.ingestion.crawler import CrawledPage

log = structlog.get_logger(__name__)
settings = get_settings()

_BATCH_SIZE = 25  # embed 25 at a time to avoid Bedrock rate limits


async def index_cruises(cruises: list[Cruise]) -> int:
    return await _bulk_index(
        items=cruises,
        index_name=settings.opensearch_cruise_index,
        text_fn=cruise_to_embed_text,
        doc_fn=cruise_to_opensearch_doc,
        id_fn=lambda c: c.id,
    )


async def index_ships(ships: list[Ship]) -> int:
    return await _bulk_index(
        items=ships,
        index_name=settings.opensearch_ship_index,
        text_fn=ship_to_embed_text,
        doc_fn=ship_to_opensearch_doc,
        id_fn=lambda s: s.id,
    )


async def index_excursions(excursions: list[Excursion]) -> int:
    return await _bulk_index(
        items=excursions,
        index_name=settings.opensearch_excursion_index,
        text_fn=excursion_to_embed_text,
        doc_fn=excursion_to_opensearch_doc,
        id_fn=lambda e: e.id,
    )


async def index_ports(ports: list[Port]) -> int:
    return await _bulk_index(
        items=ports,
        index_name=settings.opensearch_port_index,
        text_fn=port_to_embed_text,
        doc_fn=port_to_opensearch_doc,
        id_fn=lambda p: p.code,
    )


async def index_site_content(pages: list[CrawledPage]) -> int:
    client = get_opensearch_client()
    indexed = 0

    for batch_start in range(0, len(pages), _BATCH_SIZE):
        batch = pages[batch_start: batch_start + _BATCH_SIZE]
        texts = [crawled_page_to_embed_text(p) for p in batch]
        embeddings = await embed_texts_async(texts)

        actions = []
        for page, embedding in zip(batch, embeddings):
            actions.append({
                "_index": settings.opensearch_content_index,
                "_id": page.url,
                "_source": {
                    "url": page.url,
                    "page_type": page.page_type,
                    "title": page.title,
                    "body_text": page.body_text,
                    "image_url": page.metadata.get("image_url", ""),
                    "embed_text": texts[batch.index(page)],
                    "embedding": embedding,
                    "indexed_at": datetime.utcnow().isoformat(),
                },
            })

        success, _ = bulk(client, actions)
        indexed += success
        log.info("site_content_indexed", batch=batch_start // _BATCH_SIZE, count=success)

    return indexed


async def _bulk_index(
    items: list[Any],
    index_name: str,
    text_fn,
    doc_fn,
    id_fn,
) -> int:
    client = get_opensearch_client()
    indexed = 0

    for batch_start in range(0, len(items), _BATCH_SIZE):
        batch = items[batch_start: batch_start + _BATCH_SIZE]
        texts = [text_fn(item) for item in batch]
        embeddings = await embed_texts_async(texts)

        actions = [
            {
                "_index": index_name,
                "_id": id_fn(item),
                "_source": doc_fn(item, embedding),
            }
            for item, embedding in zip(batch, embeddings)
        ]

        success, errors = bulk(client, actions)
        indexed += success
        if errors:
            log.warning("bulk_index_errors", index=index_name, errors=len(errors))
        log.info("indexed_batch", index=index_name, batch=batch_start // _BATCH_SIZE, count=success)

    return indexed
