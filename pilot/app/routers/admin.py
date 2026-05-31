from fastapi import APIRouter

from app.services.crawl_service import CrawlService
from app.services.ingestion_service import IngestionService
from app.state import state

router = APIRouter(prefix="/admin", tags=["admin"])
ingestion_service = IngestionService()
crawl_service = CrawlService()


@router.post("/ingest")
async def ingest_now() -> dict:
    local_docs = ingestion_service.ingest_local_products()
    external_docs = await ingestion_service.ingest_external_cruises()

    combined = {doc.id: doc for doc in [*local_docs, *external_docs]}
    state.products.update(combined)

    return {
        "status": "ok",
        "local_count": len(local_docs),
        "external_count": len(external_docs),
        "total_products": len(state.products),
    }


@router.post("/crawl")
async def crawl_now() -> dict:
    pages = await crawl_service.crawl_seed_pages()
    state.crawl_pages.update({p.id: p for p in pages})
    return {"status": "ok", "pages_indexed": len(pages), "total_pages": len(state.crawl_pages)}


@router.get("/health")
def health() -> dict:
    return {
        "status": "healthy",
        "products": len(state.products),
        "pages": len(state.crawl_pages),
        "behavior_events": len(state.behavior_events),
    }
