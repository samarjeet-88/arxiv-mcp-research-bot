from __future__ import annotations

from pathlib import Path

from src.mcp_local.cache import LocalCache
from src.mcp_local.stats import compute_stats


def test_compute_stats_empty() -> None:
    stats = compute_stats([])
    assert stats.sample_size == 0
    assert stats.by_year == {}


def test_compute_stats_populated() -> None:
    papers = [
        {
            "arxiv_id": "2401.00001",
            "title": "Transformer Reasoning Benchmarks",
            "summary": "Transformer reasoning improves retrieval accuracy.",
            "authors": ["Alice Smith", "Bob Jones"],
            "published": "2024-01-10T00:00:00Z",
            "categories": ["cs.AI", "cs.LG"],
        },
        {
            "arxiv_id": "2502.00002",
            "title": "Agentic Reasoning Retrieval",
            "summary": "Agentic systems improve retrieval reasoning.",
            "authors": ["Alice Smith"],
            "published": "2025-02-15T00:00:00Z",
            "categories": ["cs.AI"],
        },
    ]
    stats = compute_stats(papers, top_n=5)
    assert stats.sample_size == 2
    assert stats.by_year == {"2024": 1, "2025": 1}
    assert stats.by_month == {"2024-01": 1, "2025-02": 1}
    assert stats.top_authors[0] == {"author": "Alice Smith", "count": 2}
    assert stats.category_counts["cs.AI"] == 2
    assert stats.avg_authors_per_paper == 1.5
    assert stats.date_range == {"earliest": "2024-01-10", "latest": "2025-02-15"}
    keywords = {item["keyword"] for item in stats.top_keywords}
    assert "reasoning" in keywords


def test_local_cache_roundtrip(tmp_path: Path) -> None:
    cache = LocalCache(
        db_path=str(tmp_path / "cache.db"),
        notes_path=str(tmp_path / "notes.md"),
    )
    sample = [{"arxiv_id": "2501.00001", "title": "Test Paper"}]
    saved = cache.set_papers("llm reasoning", sample)
    assert saved["cached_count"] == 1

    loaded = cache.get_papers("LLM Reasoning")
    assert loaded["found"] is True
    assert loaded["papers"] == sample

    note_res = cache.save_note("2501.00001", "Test Paper", "Key finding.")
    assert note_res["saved"] is True
    notes_content = (tmp_path / "notes.md").read_text(encoding="utf-8")
    assert "Key finding." in notes_content

