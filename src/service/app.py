from __future__ import annotations

from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException

from src.common.models import QueryRequest, QueryResponse
from src.common.settings import get_settings
from src.service.mcp_manager import MCPClientManager
from src.service.orchestrator import ResearchOrchestrator


def create_app() -> FastAPI:
    settings = get_settings()
    mcp_manager = MCPClientManager(settings.load_mcp_servers())
    orchestrator = ResearchOrchestrator(settings=settings, mcp_manager=mcp_manager)

    app = FastAPI(
        title="arXiv Research Bot Service",
        version="0.1.0",
        description=(
            "Common FastAPI service where users submit a natural-language prompt and "
            "Gemini orchestrates the Local Research MCP server (stdio) for arXiv search, "
            "exact statistics, caching, notes, and adaptive PDF extraction."
        ),
    )

    @app.get("/health")
    async def health() -> dict[str, Any]:
        _, status = await mcp_manager.discover_tools()
        all_ok = all(info.get("ok") for info in status.values()) if status else False
        return {
            "status": "ok" if all_ok else "degraded",
            "gemini_configured": bool(settings.gemini_api_key),
            "gemini_model": settings.gemini_model,
            "mcp_servers": status,
        }

    @app.get("/tools")
    async def list_tools() -> dict[str, Any]:
        tools, status = await mcp_manager.discover_tools()
        return {
            "count": len(tools),
            "servers": status,
            "tools": [
                {
                    "name": t.namespaced_name,
                    "server": t.server,
                    "original_name": t.original_name,
                    "description": t.description,
                    "input_schema": t.input_schema,
                }
                for t in tools
            ],
        }

    @app.post("/query", response_model=QueryResponse)
    async def query(request: QueryRequest) -> QueryResponse:
        try:
            return await orchestrator.run(
                prompt=request.prompt,
                include_raw_data=request.include_raw_data,
                max_tool_steps=request.max_tool_steps,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    return app


app = create_app()


def main() -> None:
    settings = get_settings()
    uvicorn.run(
        "src.service.app:app",
        host=settings.service_host,
        port=settings.service_port,
        reload=False,
    )


if __name__ == "__main__":
    main()

