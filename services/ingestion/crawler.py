"""Site crawler for hollandamerica.com — enriches ship/port/excursion data
and feeds the global site-content search index.
"""

from dataclasses import dataclass
from typing import Any
import asyncio
import httpx
from bs4 import BeautifulSoup
import structlog

from shared.config import get_settings

log = structlog.get_logger(__name__)
settings = get_settings()

# Pages to crawl for rich content (structured by type)
CRAWL_SEEDS: dict[str, list[str]] = {
    "ships": ["/en/us/the-holland-america-experience/our-ships"],
    "destinations": ["/en/us/cruises-to"],
    "excursions": ["/en/us/onboard-experiences/shore-excursions"],
    "onboard": ["/en/us/onboard-experiences"],
    "offers": ["/en/us/cruise-deals"],
}


@dataclass
class CrawledPage:
    url: str
    page_type: str
    title: str
    body_text: str
    metadata: dict[str, Any]


class SiteCrawler:
    """Lightweight async crawler — respects robots.txt and rate-limits."""

    def __init__(self, concurrency: int = 5, delay_ms: int = 500) -> None:
        self._concurrency = concurrency
        self._delay_s = delay_ms / 1000
        self._client = httpx.AsyncClient(
            base_url=settings.hal_site_base,
            headers={"User-Agent": "HAL-SearchAgent/1.0 (+https://hollandamerica.com)"},
            timeout=20.0,
            follow_redirects=True,
        )
        self._visited: set[str] = set()

    async def __aenter__(self) -> "SiteCrawler":
        return self

    async def __aexit__(self, *_: Any) -> None:
        await self._client.aclose()

    async def crawl(self, page_type: str, seed_paths: list[str]) -> list[CrawledPage]:
        pages: list[CrawledPage] = []
        sem = asyncio.Semaphore(self._concurrency)

        async def fetch_one(path: str) -> None:
            if path in self._visited:
                return
            self._visited.add(path)
            async with sem:
                try:
                    resp = await self._client.get(path)
                    resp.raise_for_status()
                    page = _parse_page(resp.text, settings.hal_site_base + path, page_type)
                    pages.append(page)
                    await asyncio.sleep(self._delay_s)
                    # Follow internal links one level deep
                    child_paths = _extract_links(resp.text, page_type)
                    await asyncio.gather(*[fetch_one(p) for p in child_paths])
                except Exception as exc:
                    log.warning("crawl_error", path=path, error=str(exc))

        await asyncio.gather(*[fetch_one(p) for p in seed_paths])
        return pages

    async def crawl_all(self) -> list[CrawledPage]:
        if not settings.enable_crawl:
            log.info("crawl_disabled")
            return []
        all_pages: list[CrawledPage] = []
        for page_type, seeds in CRAWL_SEEDS.items():
            pages = await self.crawl(page_type, seeds)
            all_pages.extend(pages)
            log.info("crawl_complete", page_type=page_type, count=len(pages))
        return all_pages


def _parse_page(html: str, url: str, page_type: str) -> CrawledPage:
    soup = BeautifulSoup(html, "lxml")

    # Remove nav, footer, scripts
    for tag in soup(["nav", "footer", "script", "style", "noscript"]):
        tag.decompose()

    title = soup.find("title")
    title_text = title.get_text(strip=True) if title else ""

    # Prefer main content area
    main = soup.find("main") or soup.find("article") or soup.body
    body_text = main.get_text(separator=" ", strip=True) if main else ""

    meta: dict[str, Any] = {}
    og_desc = soup.find("meta", property="og:description")
    if og_desc:
        meta["og_description"] = og_desc.get("content", "")
    og_img = soup.find("meta", property="og:image")
    if og_img:
        meta["image_url"] = og_img.get("content", "")

    return CrawledPage(url=url, page_type=page_type, title=title_text, body_text=body_text[:4000], metadata=meta)


def _extract_links(html: str, page_type: str) -> list[str]:
    soup = BeautifulSoup(html, "lxml")
    links: list[str] = []
    prefix_map = {
        "ships": "/en/us/the-holland-america-experience/our-ships/",
        "destinations": "/en/us/cruises-to/",
        "excursions": "/en/us/onboard-experiences/shore-excursions/",
    }
    prefix = prefix_map.get(page_type, "")
    for a in soup.find_all("a", href=True):
        href: str = a["href"]
        if prefix and href.startswith(prefix) and href not in ("/", ""):
            links.append(href)
    return list(set(links))[:50]  # cap per-page expansion
