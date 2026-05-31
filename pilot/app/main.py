from contextlib import asynccontextmanager

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI

from app.config import settings
from app.routers import admin, behavior, conversation, search
from app.services.crawl_service import CrawlService
from app.services.ingestion_service import IngestionService
from app.state import state

scheduler = AsyncIOScheduler()
ingestion_service = IngestionService()
crawl_service = CrawlService()


async def refresh_index() -> None:
    local_docs = ingestion_service.ingest_local_products()
    external_docs = await ingestion_service.ingest_external_cruises()
    state.products.update({d.id: d for d in [*local_docs, *external_docs]})

    if settings.enable_crawl:
        pages = await crawl_service.crawl_seed_pages()
        state.crawl_pages.update({p.id: p for p in pages})


@asynccontextmanager
async def lifespan(_: FastAPI):
    await refresh_index()
    scheduler.add_job(refresh_index, "interval", minutes=settings.ingest_interval_minutes)
    scheduler.start()
    try:
        yield
    finally:
        scheduler.shutdown(wait=False)


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.include_router(admin.router)
app.include_router(search.router)
app.include_router(behavior.router)
app.include_router(conversation.router)


@app.get("/")
def root() -> dict:
    return {
        "name": settings.app_name,
        "message": "Agentic search API is running",
        "endpoints": [
            "/admin/health",
            "/admin/ingest",
            "/admin/crawl",
            "/search",
            "/behavior/event",
            "/behavior/recommendation-metrics",
            "/conversation/chat",
        ],
    }
