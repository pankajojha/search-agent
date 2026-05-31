"""Scheduled ingestion pipeline — triggered by EventBridge or run manually."""

import asyncio
import structlog
from shared.config import get_settings
from services.ingestion.hal_connector import HALConnector
from services.ingestion.crawler import SiteCrawler
from services.indexing.bulk_indexer import (
    index_cruises, index_ships, index_excursions, index_ports, index_site_content
)

log = structlog.get_logger(__name__)
settings = get_settings()


async def run_cruise_ingestion() -> dict:
    """Full cruise index refresh — runs every hour."""
    if not settings.enable_external_ingest:
        log.info("external_ingest_disabled")
        return {"status": "skipped", "reason": "ENABLE_EXTERNAL_INGEST=false"}

    log.info("cruise_ingestion_start")
    async with HALConnector() as connector:
        cruises = await connector.fetch_all_cruises()
    log.info("cruises_fetched", count=len(cruises))

    indexed = await index_cruises(cruises)
    log.info("cruise_ingestion_complete", indexed=indexed)
    return {"status": "ok", "cruises_indexed": indexed}


async def run_ship_ingestion() -> dict:
    if not settings.enable_external_ingest:
        return {"status": "skipped"}

    async with HALConnector() as connector:
        ships = await connector.fetch_ships()
    indexed = await index_ships(ships)
    return {"status": "ok", "ships_indexed": indexed}


async def run_port_ingestion() -> dict:
    if not settings.enable_external_ingest:
        return {"status": "skipped"}

    async with HALConnector() as connector:
        ports = await connector.fetch_ports()
    indexed = await index_ports(ports)
    return {"status": "ok", "ports_indexed": indexed}


async def run_site_crawl() -> dict:
    """Crawl HAL site for content enrichment — runs once per day."""
    async with SiteCrawler() as crawler:
        pages = await crawler.crawl_all()
    if not pages:
        return {"status": "skipped", "reason": "crawl disabled or no pages"}
    indexed = await index_site_content(pages)
    return {"status": "ok", "pages_indexed": indexed}


async def run_full_ingestion() -> dict:
    """Bootstrap or full refresh of all indexes."""
    results = await asyncio.gather(
        run_cruise_ingestion(),
        run_ship_ingestion(),
        run_port_ingestion(),
        run_site_crawl(),
        return_exceptions=True,
    )
    labels = ["cruises", "ships", "ports", "site"]
    return {label: r for label, r in zip(labels, results)}


# Lambda handler for EventBridge triggers
def lambda_handler(event: dict, context) -> dict:
    job = event.get("job", "cruises")
    handlers = {
        "cruises": run_cruise_ingestion,
        "ships": run_ship_ingestion,
        "ports": run_port_ingestion,
        "site_crawl": run_site_crawl,
        "full": run_full_ingestion,
    }
    fn = handlers.get(job, run_cruise_ingestion)
    return asyncio.run(fn())
