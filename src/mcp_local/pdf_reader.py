from __future__ import annotations

import io
import re
from typing import Any

import httpx
from pypdf import PdfReader


def _normalize_pdf_url(pdf_url_or_id: str) -> str:
    value = pdf_url_or_id.strip()
    if value.startswith("http://") or value.startswith("https://"):
        if "arxiv.org/abs/" in value:
            paper_id = value.split("arxiv.org/abs/")[-1].strip("/")
            return f"https://arxiv.org/pdf/{paper_id}.pdf"
        return value
    clean_id = re.sub(r"^arXiv:", "", value, flags=re.IGNORECASE).strip()
    return f"https://arxiv.org/pdf/{clean_id}.pdf"


async def extract_pdf_text(
    pdf_url_or_id: str,
    max_pages: int = 5,
    max_chars: int = 12000,
    timeout: float = 30.0,
) -> dict[str, Any]:
    """Download an arXiv PDF into memory and extract text from the first N pages."""
    url = _normalize_pdf_url(pdf_url_or_id)
    max_pages = max(1, min(max_pages, 15))
    max_chars = max(1000, min(max_chars, 40000))

    headers = {"User-Agent": "arxiv-research-mcp-bot/0.1 (FastAPI MCP)"}
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        response = await client.get(url, headers=headers)
        response.raise_for_status()
        pdf_bytes = response.content

    reader = PdfReader(io.BytesIO(pdf_bytes))
    total_pages = len(reader.pages)
    pages_to_read = min(total_pages, max_pages)

    chunks: list[str] = []
    current_len = 0
    for idx in range(pages_to_read):
        page_text = (reader.pages[idx].extract_text() or "").strip()
        if not page_text:
            continue
        header = f"\n--- Page {idx + 1} ---\n"
        remaining = max_chars - current_len
        if remaining <= len(header):
            break
        snippet = page_text[: remaining - len(header)]
        chunks.append(header + snippet)
        current_len += len(header) + len(snippet)
        if current_len >= max_chars:
            break

    return {
        "pdf_url": url,
        "total_pages": total_pages,
        "pages_extracted": pages_to_read,
        "truncated": current_len >= max_chars or pages_to_read < total_pages,
        "text": "".join(chunks).strip(),
    }

