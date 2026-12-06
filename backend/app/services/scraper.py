import hashlib
import re
from dataclasses import dataclass

import httpx
import trafilatura
from selectolax.lexbor import LexborHTMLParser as HTMLParser
from selectolax.lexbor import SelectolaxError

from app.core.config import settings
from app.models.competitor import Competitor


class ScrapeError(Exception):
    pass


@dataclass(frozen=True)
class ScrapedContent:
    clean_text: str
    content_hash: str
    http_status: int
    extraction_method: str


async def fetch_html(url: str) -> tuple[str, int]:
    headers = {
        "User-Agent": settings.scraper_user_agent,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }
    try:
        async with httpx.AsyncClient(
            follow_redirects=True,
            timeout=settings.request_timeout_seconds,
            headers=headers,
        ) as client:
            response = await client.get(url)
            response.raise_for_status()
    except httpx.HTTPStatusError as error:
        raise ScrapeError(f"HTTP {error.response.status_code} while fetching {url}") from error
    except httpx.RequestError as error:
        raise ScrapeError(f"Could not fetch {url}: {error}") from error
    return response.text, response.status_code


def extract_main_text(html: str, url: str, http_status: int = 200) -> ScrapedContent:
    clean_text = trafilatura.extract(
        html,
        url=url,
        favor_precision=True,
        include_tables=True,
        include_comments=False,
    )
    if not clean_text or not clean_text.strip():
        parser = HTMLParser(html)
        for node in parser.css("script, style, noscript, svg, iframe"):
            node.decompose()
        body = parser.css_first("body")
        clean_text = body.text(separator=" ", strip=True) if body else parser.text(
            separator=" ", strip=True
        )
    normalized_text = "\n".join(
        line
        for raw_line in clean_text.splitlines()
        if (line := re.sub(r"[ \t]+", " ", raw_line).strip())
    )
    return ScrapedContent(
        clean_text=normalized_text,
        content_hash=hashlib.sha256(normalized_text.encode("utf-8")).hexdigest(),
        http_status=http_status,
        extraction_method="static",
    )


def select_html(html: str, selector: str) -> str:
    try:
        selected = HTMLParser(html).css_first(selector)
    except SelectolaxError as error:
        raise ScrapeError(f"Invalid CSS selector {selector!r}: {error}") from error
    if selected is None:
        raise ScrapeError(f"CSS selector {selector!r} did not match any page content")
    return selected.html


async def scrape_competitor(competitor: Competitor) -> ScrapedContent:
    html, http_status = await fetch_html(competitor.url)
    if competitor.css_selector:
        html = select_html(html, competitor.css_selector)
    return extract_main_text(html, competitor.url, http_status)
