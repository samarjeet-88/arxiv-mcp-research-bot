from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class Paper(BaseModel):
    """Normalized arXiv paper representation."""

    arxiv_id: str
    title: str
    authors: list[str] = Field(default_factory=list)
    published: str = ""
    updated: str = ""
    categories: list[str] = Field(default_factory=list)
    summary: str = ""
    pdf_url: str = ""
    abs_url: str = ""


class ResearchStats(BaseModel):
    """Computed statistics over a set of research papers."""

    sample_size: int
    by_year: dict[str, int] = Field(default_factory=dict)
    by_month: dict[str, int] = Field(default_factory=dict)
    top_authors: list[dict[str, Any]] = Field(default_factory=list)
    category_counts: dict[str, int] = Field(default_factory=dict)
    top_keywords: list[dict[str, Any]] = Field(default_factory=list)
    date_range: dict[str, str] = Field(default_factory=dict)
    avg_authors_per_paper: float = 0.0


class QueryRequest(BaseModel):
    """Incoming prompt request to the common FastAPI service."""

    prompt: str = Field(..., min_length=1, description="Natural-language research question.")
    include_raw_data: bool = Field(
        default=True,
        description="Whether to include retrieved papers and computed statistics in the response.",
    )
    max_tool_steps: int = Field(
        default=8,
        ge=1,
        le=20,
        description="Maximum number of LLM tool-calling iterations.",
    )


class QueryResponse(BaseModel):
    """Structured response from the common FastAPI service."""

    answer: str
    papers: list[dict[str, Any]] = Field(default_factory=list)
    stats: dict[str, Any] | None = None
    tools_used: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

