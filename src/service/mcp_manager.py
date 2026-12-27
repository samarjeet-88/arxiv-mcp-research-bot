from __future__ import annotations

import json
import sys
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, AsyncIterator

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from src.common.settings import MCPServerConfig

TOOL_SEP = "__"


@dataclass
class NamespacedTool:
    server: str
    original_name: str
    namespaced_name: str
    description: str
    input_schema: dict[str, Any]


def _extract_tool_result(result: Any) -> Any:
    """Convert an MCP CallToolResult into JSON-serializable Python data."""
    structured = getattr(result, "structuredContent", None)
    if structured is not None:
        return structured

    content = getattr(result, "content", None) or []
    texts: list[str] = []
    for item in content:
        text = getattr(item, "text", None)
        if text is not None:
            texts.append(text)
    if len(texts) == 1:
        try:
            return json.loads(texts[0])
        except json.JSONDecodeError:
            return {"text": texts[0]}
    if texts:
        return {"text": "\n".join(texts)}
    return {"result": None}


class MCPClientManager:
    """Manager for local (stdio) MCP servers."""

    def __init__(self, servers: dict[str, MCPServerConfig]) -> None:
        self.servers = {name: cfg for name, cfg in servers.items() if cfg.enabled}

    @asynccontextmanager
    async def _open_session(self, name: str, cfg: MCPServerConfig) -> AsyncIterator[ClientSession]:
        if cfg.transport != "stdio":
            raise ValueError(f"Unsupported MCP transport '{cfg.transport}' for server '{name}'.")

        command = cfg.command or sys.executable
        # Prefer the current virtualenv python when config specifies "python"
        if command == "python":
            command = sys.executable
        params = StdioServerParameters(
            command=command,
            args=cfg.args,
            env=cfg.env or None,
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield session

    async def discover_tools(self) -> tuple[list[NamespacedTool], dict[str, dict[str, Any]]]:
        """Discover tools from all enabled local MCP servers and report per-server status."""
        tools: list[NamespacedTool] = []
        status: dict[str, dict[str, Any]] = {}

        for name, cfg in self.servers.items():
            try:
                async with self._open_session(name, cfg) as session:
                    listed = await session.list_tools()
                    server_tools = getattr(listed, "tools", [])
                    for tool in server_tools:
                        schema = getattr(tool, "inputSchema", None) or {
                            "type": "object",
                            "properties": {},
                        }
                        tools.append(
                            NamespacedTool(
                                server=name,
                                original_name=tool.name,
                                namespaced_name=f"{name}{TOOL_SEP}{tool.name}",
                                description=getattr(tool, "description", "") or "",
                                input_schema=schema,
                            )
                        )
                    status[name] = {
                        "ok": True,
                        "transport": cfg.transport,
                        "tool_count": len(server_tools),
                        "tools": [t.name for t in server_tools],
                    }
            except Exception as exc:
                status[name] = {
                    "ok": False,
                    "transport": cfg.transport,
                    "error": str(exc),
                }

        return tools, status

    async def call_tool(self, namespaced_name: str, arguments: dict[str, Any]) -> Any:
        """Dispatch a namespaced tool call (e.g. 'local__search_arxiv') to the owning MCP server."""
        if TOOL_SEP not in namespaced_name:
            raise ValueError(f"Invalid namespaced tool name: '{namespaced_name}'")
        server_name, original_name = namespaced_name.split(TOOL_SEP, 1)
        cfg = self.servers.get(server_name)
        if not cfg:
            raise ValueError(f"Unknown MCP server '{server_name}' for tool '{namespaced_name}'")

        async with self._open_session(server_name, cfg) as session:
            result = await session.call_tool(original_name, arguments=arguments or {})
            is_error = getattr(result, "isError", False)
            data = _extract_tool_result(result)
            if is_error:
                raise RuntimeError(f"Tool '{namespaced_name}' returned error: {data}")
            return data
