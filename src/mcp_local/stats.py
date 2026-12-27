from __future__ import annotations

import re
from collections import Counter
from typing import Any

from src.common.models import ResearchStats

_STOPWORDS = {
    "the", "and", "for", "that", "with", "this", "from", "are", "was", "were",
    "have", "has", "had", "not", "but", "can", "will", "also", "more", "than",
    "into", "over", "such", "their", "these", "those", "which", "when", "where",
    "while", "been", "being", "about", "using", "used", "use", "based", "via",
    "show", "shows", "shown", "result", "results", "paper", "propose", "proposed",
    "approach", "method", "methods", "model", "models", "task", "tasks", "new",
    "our", "its", "they", "them", "between", "through", "across", "within", "both",
    "each", "other", "may", "one", "two", "three", "first", "well", "we", "et", "al",
}


def compute_stats(papers: list[dict[str, Any]], top_n: int = 10) -> ResearchStats:
    """Compute exact statistics over a list of normalized paper dicts."""
    if not papers:
        return ResearchStats(sample_size=0)

    year_counter: Counter[str] = Counter()
    month_counter: Counter[str] = Counter()
    author_counter: Counter[str] = Counter()
    category_counter: Counter[str] = Counter()
    keyword_counter: Counter[str] = Counter()
    dates: list[str] = []
    total_authors = 0

    for paper in papers:
        published = str(paper.get("published") or "").strip()
        if len(published) >= 4 and published[:4].isdigit():
            year_counter[published[:4]] += 1
        if len(published) >= 7 and published[4] == "-":
            month_counter[published[:7]] += 1
            dates.append(published[:10])

        authors = paper.get("authors") or []
        if isinstance(authors, list):
            total_authors += len(authors)
            for author in authors:
                name = str(author).strip()
                if name:
                    author_counter[name] += 1

        categories = paper.get("categories") or []
        if isinstance(categories, list):
            for cat in categories:
                term = str(cat).strip()
                if term:
                    category_counter[term] += 1

        text = f"{paper.get('title', '')} {paper.get('summary', '')}".lower()
        tokens = re.findall(r"[a-z][a-z0-9\-]{2,}", text)
        for token in tokens:
            if token not in _STOPWORDS:
                keyword_counter[token] += 1

    date_range: dict[str, str] = {}
    if dates:
        dates.sort()
        date_range = {"earliest": dates[0], "latest": dates[-1]}

    return ResearchStats(
        sample_size=len(papers),
        by_year=dict(sorted(year_counter.items())),
        by_month=dict(sorted(month_counter.items())),
        top_authors=[
            {"author": name, "count": count}
            for name, count in author_counter.most_common(top_n)
        ],
        category_counts=dict(category_counter.most_common(top_n)),
        top_keywords=[
            {"keyword": word, "count": count}
            for word, count in keyword_counter.most_common(top_n)
        ],
        date_range=date_range,
        avg_authors_per_paper=round(total_authors / len(papers), 2),
    )

