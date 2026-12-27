# arXiv Research Bot (FastAPI + Local MCP + Gemini)

A common **FastAPI** service where users send a natural-language prompt and get back grounded research paper results, exact statistics, and adaptive summaries powered by **Gemini** and a **Local Research MCP Server (`stdio`)**.

## Tools Exposed by the Local MCP Server

- `search_arxiv` — Search arXiv papers by keyword, category, and sort order
- `get_paper` — Fetch full metadata and abstract for a single paper ID/URL
- `get_recent_by_category` — List the latest submissions in a category (e.g. `cs.AI`)
- `compute_research_stats` — Compute exact counts by year/month, top authors, categories, and keywords
- `cache_papers` / `get_cached_papers` — Local SQLite cache for retrieved papers
- `save_research_note` — Append markdown notes to a local research log
- `extract_paper_pdf_text` — Download and extract text from a paper's PDF when the user asks for deeper details beyond the abstract

## Project Layout

```text
config/mcp_servers.json       # Configures the local (stdio) MCP server
src/common/models.py          # Shared Pydantic schemas
src/common/settings.py        # .env and MCP config loader
src/mcp_local/                # Local research MCP server (stdio: arXiv, stats, cache, notes, PDF)
src/service/                  # Common FastAPI service (/health, /tools, /query) + Gemini orchestrator
tests/                        # Unit tests
```

## Setup

1. Install dependencies with `uv`:
   ```bash
   uv sync --extra dev
   ```
2. Copy `.env.example` to `.env` and add your Gemini API key:
   ```bash
   cp .env.example .env
   ```
   Set `GEMINI_API_KEY=...` inside `.env`.

## Running the Service

Start the **Common FastAPI Service** (port `8000`):
```bash
uv run uvicorn src.service.app:app --host 127.0.0.1 --port 8000
```

> You do **not** need to start the Local MCP server manually—the FastAPI service launches it automatically via `stdio` using `config/mcp_servers.json`.

## Endpoints & Example Requests

```bash
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/tools

curl -X POST http://127.0.0.1:8000/query \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Find 10 recent papers on LLM reasoning, give me statistics by year and top authors, and summarize the top paper."
  }'
```

## Running Tests

```bash
uv run pytest
```
