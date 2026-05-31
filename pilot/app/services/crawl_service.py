from typing import List
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

from app.config import settings
from app.models import ProductDocument, ProductType


class CrawlService:
    async def crawl_seed_pages(self) -> List[ProductDocument]:
        if not settings.enable_crawl:
            return []

        urls = [
            settings.crawl_base_url,
            urljoin(settings.crawl_base_url + "/", "find-a-cruise"),
            urljoin(settings.crawl_base_url + "/", "ships"),
            urljoin(settings.crawl_base_url + "/", "shore-excursions"),
            urljoin(settings.crawl_base_url + "/", "ports"),
        ]

        docs: List[ProductDocument] = []
        async with httpx.AsyncClient(timeout=20) as client:
            for url in urls:
                try:
                    response = await client.get(url)
                    response.raise_for_status()
                except Exception:
                    continue

                soup = BeautifulSoup(response.text, "html.parser")
                title = (soup.title.string if soup.title else url).strip()
                body = " ".join(p.get_text(" ", strip=True) for p in soup.find_all("p")[:20])
                docs.append(
                    ProductDocument(
                        id=f"page:{url}",
                        product_type=ProductType.page,
                        title=title,
                        description=body[:2000],
                        tags=["crawl", "global-search"],
                        metadata={"url": url},
                    )
                )
        return docs
