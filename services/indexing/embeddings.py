"""Generates vector embeddings using Amazon Titan Text Embeddings v2."""

import json
import asyncio
from functools import lru_cache
import structlog

from shared.aws_clients import get_bedrock_runtime
from shared.config import get_settings

log = structlog.get_logger(__name__)
settings = get_settings()

# Titan v2 supports 1024-dim embeddings and up to 8192 tokens
EMBEDDING_DIM = 1024
_MAX_CHARS = 25000  # safe char limit before tokenisation


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed a batch of texts synchronously (Bedrock has no native batch API)."""
    client = get_bedrock_runtime()
    embeddings: list[list[float]] = []

    for text in texts:
        text = text[:_MAX_CHARS]
        body = json.dumps({"inputText": text, "dimensions": EMBEDDING_DIM, "normalize": True})
        try:
            response = client.invoke_model(
                modelId=settings.bedrock_embedding_model_id,
                body=body,
                contentType="application/json",
                accept="application/json",
            )
            result = json.loads(response["body"].read())
            embeddings.append(result["embedding"])
        except Exception as exc:
            log.error("embed_error", error=str(exc))
            embeddings.append([0.0] * EMBEDDING_DIM)

    return embeddings


async def embed_texts_async(texts: list[str]) -> list[list[float]]:
    """Run embedding in a thread pool so it doesn't block the event loop."""
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, embed_texts, texts)


def embed_single(text: str) -> list[float]:
    return embed_texts([text])[0]
