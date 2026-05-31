from fastapi import APIRouter
from services.indexing.opensearch_client import get_opensearch_client
from shared.config import get_settings

router = APIRouter(tags=["ops"])
settings = get_settings()


@router.get("/health")
async def health() -> dict:
    return {"status": "ok", "environment": settings.environment}


@router.get("/health/deep")
async def deep_health() -> dict:
    checks: dict = {}

    try:
        client = get_opensearch_client()
        info = client.info()
        checks["opensearch"] = {"status": "ok", "version": info.get("version", {}).get("number")}
    except Exception as exc:
        checks["opensearch"] = {"status": "error", "error": str(exc)}

    all_ok = all(v.get("status") == "ok" for v in checks.values())
    return {"status": "ok" if all_ok else "degraded", "checks": checks}
