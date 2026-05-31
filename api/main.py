"""FastAPI application entry point."""

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes import search, agent, behavioral, health
from shared.config import get_settings

settings = get_settings()

log = structlog.get_logger(__name__)

app = FastAPI(
    title="HAL Agentic Search Platform",
    description="Holland America Line conversational cruise search with AI-powered recommendations",
    version="0.1.0",
    docs_url="/docs" if settings.environment != "production" else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://www.hollandamerica.com", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(search.router, prefix="/api/v1")
app.include_router(agent.router, prefix="/api/v1")
app.include_router(behavioral.router, prefix="/api/v1")


@app.on_event("startup")
async def startup() -> None:
    log.info("app_startup", environment=settings.environment)
