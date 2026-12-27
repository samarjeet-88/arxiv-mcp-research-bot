from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer

from src.common.settings import get_settings
from src.mcp_local.arxiv_client import ArxivClient, SortBy, SortOrder
from src.mcp_local.cache import LocalCache
from src.mcp_local.pdf_reader import extract_pdf_text
from src.mcp_local.stats import compute_stats

settings = get_settings()
arxiv_client = ArxivClient()
cache = LocalCache(db_path=settings.local_cache_db, notes_path=settings.local_notes_file)

mcp = MCPServer("research-local-mcp")


@mcp.tool()
async def search_arxiv(
    query: str,
    max_results: int = 10,
    category: str | None = None,
    sort_by: SortBy = "relevance",
    sort_order: SortOrder = "descending",
) -> dict[str, Any]:
    """Search arXiv papers by keyword query, optional category (e.g. cs.AI, cs.LG, cs.CL), and sort order."""
    papers = await arxiv_client.search(
        query=query,
        max_results=max_results,
        category=category,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return {
        "query": query,
        "category": category,
        "count": len(papers),
        "papers": [p.model_dump() for p in papers],
    }


@mcp.tool()
async def get_paper(arxiv_id: str) -> dict[str, Any]:
    """Fetch full metadata and abstract for a single arXiv paper by ID (e.g. '2401.12345') or URL."""
    paper = await arxiv_client.get_paper(arxiv_id)
    if not paper:
        return {"found": False, "arxiv_id": arxiv_id, "paper": None}
    return {"found": True, "arxiv_id": paper.arxiv_id, "paper": paper.model_dump()}


@mcp.tool()
async def get_recent_by_category(category: str = "cs.AI", max_results: int = 10) -> dict[str, Any]:
    """Fetch the most recently submitted papers in a given arXiv category (e.g. cs.AI, cs.LG, stat.ML)."""
    papers = await arxiv_client.get_recent_by_category(category=category, max_results=max_results)
    return {
        "category": category,
        "count": len(papers),
        "papers": [p.model_dump() for p in papers],
    }


@mcp.tool()
def compute_research_stats(papers: list[dict[str, Any]], top_n: int = 10) -> dict[str, Any]:
    """Compute exact statistics over retrieved arXiv papers (by year, by month, top authors, categories, keywords)."""
    stats = compute_stats(papers, top_n=top_n)
    return stats.model_dump()


@mcp.tool()
def cache_papers(query_key: str, papers: list[dict[str, Any]]) -> dict[str, Any]:
    """Store a list of arXiv papers in the local SQLite cache under a query key."""
    return cache.set_papers(query_key=query_key, papers=papers)


@mcp.tool()
def get_cached_papers(query_key: str) -> dict[str, Any]:
    """Retrieve previously cached arXiv papers by query key from the local SQLite cache."""
    return cache.get_papers(query_key=query_key)


@mcp.tool()
def save_research_note(arxiv_id: str, title: str, note: str) -> dict[str, Any]:
    """Save a markdown summary or note for an arXiv paper into the local research notes file."""
    return cache.save_note(arxiv_id=arxiv_id, title=title, note=note)


@mcp.tool()
async def extract_paper_pdf_text(
    pdf_url_or_id: str,
    max_pages: int = 5,
    max_chars: int = 12000,
) -> dict[str, Any]:
    """Download an arXiv PDF and extract text for deeper paper summaries. Use only when the user asks for details beyond the abstract."""
    return await extract_pdf_text(
        pdf_url_or_id=pdf_url_or_id,
        max_pages=max_pages,
        max_chars=max_chars,
    )


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
