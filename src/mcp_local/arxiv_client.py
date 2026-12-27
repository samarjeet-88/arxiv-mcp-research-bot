from __future__ import annotations

import asyncio
import re
import time
import xml.etree.ElementTree as ET
from typing import Literal

import httpx

from src.common.models import Paper

ARXIV_API_URL = "https://export.arxiv.org/api/query"
ATOM_NS = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}

SortBy = Literal["relevance", "lastUpdatedDate", "submittedDate"]
SortOrder = Literal["ascending", "descending"]


def _clean_text(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def _extract_arxiv_id(entry_id: str) -> str:
    raw = entry_id.rstrip("/").split("/")[-1]
    return raw


def parse_arxiv_feed(xml_text: str) -> list[Paper]:
    """Parse arXiv Atom XML feed into normalized Paper objects."""
    root = ET.fromstring(xml_text)
    papers: list[Paper] = []

    for entry in root.findall("atom:entry", ATOM_NS):
        entry_id = _clean_text(entry.findtext("atom:id", default="", namespaces=ATOM_NS))
        arxiv_id = _extract_arxiv_id(entry_id)
        if not arxiv_id or arxiv_id == "api":
            continue

        title = _clean_text(entry.findtext("atom:title", default="", namespaces=ATOM_NS))
        summary = _clean_text(entry.findtext("atom:summary", default="", namespaces=ATOM_NS))
        published = _clean_text(entry.findtext("atom:published", default="", namespaces=ATOM_NS))
        updated = _clean_text(entry.findtext("atom:updated", default="", namespaces=ATOM_NS))

        authors = [
            _clean_text(author.findtext("atom:name", default="", namespaces=ATOM_NS))
            for author in entry.findall("atom:author", ATOM_NS)
        ]
        authors = [a for a in authors if a]

        categories = []
        for cat in entry.findall("atom:category", ATOM_NS):
            term = cat.attrib.get("term", "").strip()
            if term and term not in categories:
                categories.append(term)

        pdf_url = ""
        abs_url = entry_id or f"https://arxiv.org/abs/{arxiv_id}"
        for link in entry.findall("atom:link", ATOM_NS):
            href = link.attrib.get("href", "").strip()
            link_type = link.attrib.get("type", "").strip()
            title_attr = link.attrib.get("title", "").strip()
            if title_attr == "pdf" or link_type == "application/pdf":
                pdf_url = href
            elif link.attrib.get("rel") == "alternate" and href:
                abs_url = href

        if not pdf_url and arxiv_id:
            base_id = re.sub(r"v\d+$", "", arxiv_id)
            pdf_url = f"https://arxiv.org/pdf/{base_id}.pdf"

        papers.append(
            Paper(
                arxiv_id=arxiv_id,
                title=title,
                authors=authors,
                published=published,
                updated=updated,
                categories=categories,
                summary=summary,
                pdf_url=pdf_url,
                abs_url=abs_url,
            )
        )

    return papers


class ArxivClient:
    """Async client for the arXiv Atom API with polite rate limiting and retries."""

    def __init__(self, timeout: float = 20.0, min_interval_seconds: float = 1.0) -> None:
        self.timeout = timeout
        self.min_interval_seconds = min_interval_seconds
        self._last_request_ts = 0.0
        self._lock = asyncio.Lock()

    async def _throttled_get(self, params: dict[str, str | int]) -> str:
        async with self._lock:
            elapsed = time.monotonic() - self._last_request_ts
            if elapsed < self.min_interval_seconds:
                await asyncio.sleep(self.min_interval_seconds - elapsed)

            headers = {"User-Agent": "arxiv-research-mcp-bot/0.1 (FastAPI MCP)"}
            async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True) as client:
                last_err: Exception | None = None
                for attempt in range(3):
                    try:
                        response = await client.get(ARXIV_API_URL, params=params, headers=headers)
                        response.raise_for_status()
                        self._last_request_ts = time.monotonic()
                        return response.text
                    except (httpx.HTTPError, httpx.TimeoutException) as exc:
                        last_err = exc
                        if attempt < 2:
                            await asyncio.sleep(1.5 * (attempt + 1))
                raise RuntimeError(f"arXiv API request failed: {last_err}")

    async def search(
        self,
        query: str,
        max_results: int = 10,
        category: str | None = None,
        sort_by: SortBy = "relevance",
        sort_order: SortOrder = "descending",
    ) -> list[Paper]:
        max_results = max(1, min(max_results, 50))
        q = query.strip()
        if category:
            cat = category.strip()
            search_query = f"cat:{cat} AND all:{q}" if q else f"cat:{cat}"
        else:
            search_query = f"all:{q}" if q and ":" not in q else q

        params: dict[str, str | int] = {
            "search_query": search_query,
            "start": 0,
            "max_results": max_results,
            "sortBy": sort_by,
            "sortOrder": sort_order,
        }
        xml_text = await self._throttled_get(params)
        return parse_arxiv_feed(xml_text)

    async def get_paper(self, arxiv_id: str) -> Paper | None:
        clean_id = arxiv_id.strip().replace("arXiv:", "").replace("arxiv:", "")
        if "arxiv.org/abs/" in clean_id:
            clean_id = clean_id.split("arxiv.org/abs/")[-1].strip("/")
        elif "arxiv.org/pdf/" in clean_id:
            clean_id = clean_id.split("arxiv.org/pdf/")[-1].replace(".pdf", "").strip("/")

        params: dict[str, str | int] = {"id_list": clean_id, "max_results": 1}
        xml_text = await self._throttled_get(params)
        papers = parse_arxiv_feed(xml_text)
        return papers[0] if papers else None

    async def get_recent_by_category(self, category: str, max_results: int = 10) -> list[Paper]:
        return await self.search(
            query="",
            max_results=max_results,
            category=category,
            sort_by="submittedDate",
            sort_order="descending",
        )

