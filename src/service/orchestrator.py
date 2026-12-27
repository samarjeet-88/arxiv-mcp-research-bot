from __future__ import annotations

from typing import Any

from google import genai
from google.genai import types

from src.common.models import QueryResponse
from src.common.settings import Settings
from src.service.mcp_manager import MCPClientManager, NamespacedTool
from src.service.prompts import SYSTEM_PROMPT

_SUPPORTED_SCHEMA_KEYS = {
    "type",
    "description",
    "properties",
    "required",
    "items",
    "enum",
    "nullable",
}


def sanitize_json_schema(schema: Any) -> dict[str, Any]:
    """Convert MCP JSON Schema into a clean subset accepted by Gemini FunctionDeclaration."""
    if not isinstance(schema, dict):
        return {"type": "object", "properties": {}}

    cleaned: dict[str, Any] = {}

    # Handle Pydantic-style nullable fields: {"anyOf": [{"type": "string"}, {"type": "null"}]}
    if "anyOf" in schema and isinstance(schema["anyOf"], list):
        non_null = [s for s in schema["anyOf"] if isinstance(s, dict) and s.get("type") != "null"]
        has_null = any(isinstance(s, dict) and s.get("type") == "null" for s in schema["anyOf"])
        if non_null:
            merged = sanitize_json_schema(non_null[0])
            if has_null:
                merged["nullable"] = True
            if "description" in schema and "description" not in merged:
                merged["description"] = schema["description"]
            return merged

    for key, value in schema.items():
        if key not in _SUPPORTED_SCHEMA_KEYS:
            continue
        if key == "properties" and isinstance(value, dict):
            cleaned["properties"] = {k: sanitize_json_schema(v) for k, v in value.items()}
        elif key == "items" and isinstance(value, dict):
            cleaned["items"] = sanitize_json_schema(value)
        elif key == "type" and isinstance(value, list):
            non_null_types = [t for t in value if t != "null"]
            cleaned["type"] = non_null_types[0] if non_null_types else "string"
            if "null" in value:
                cleaned["nullable"] = True
        else:
            cleaned[key] = value

    if "type" not in cleaned:
        cleaned["type"] = "object" if "properties" in cleaned else "string"
    if cleaned.get("type") == "object" and "properties" not in cleaned:
        cleaned["properties"] = {}

    return cleaned


def build_gemini_tools(tools: list[NamespacedTool]) -> list[types.Tool]:
    declarations = [
        types.FunctionDeclaration(
            name=tool.namespaced_name,
            description=tool.description or f"MCP tool {tool.original_name} from {tool.server}.",
            parameters=sanitize_json_schema(tool.input_schema),
        )
        for tool in tools
    ]
    if not declarations:
        return []
    return [types.Tool(function_declarations=declarations)]


class ResearchOrchestrator:
    """Runs the Gemini tool-calling loop across both local and remote MCP servers."""

    def __init__(self, settings: Settings, mcp_manager: MCPClientManager) -> None:
        self.settings = settings
        self.mcp_manager = mcp_manager

    def _create_client(self) -> genai.Client:
        if not self.settings.gemini_api_key:
            raise ValueError(
                "GEMINI_API_KEY is not set. Add it to your .env file before calling POST /query."
            )
        return genai.Client(api_key=self.settings.gemini_api_key)

    async def run(
        self,
        prompt: str,
        include_raw_data: bool = True,
        max_tool_steps: int = 8,
    ) -> QueryResponse:
        tools, server_status = await self.mcp_manager.discover_tools()
        warnings: list[str] = []
        for server_name, info in server_status.items():
            if not info.get("ok"):
                warnings.append(
                    f"MCP server '{server_name}' is unavailable: {info.get('error', 'unknown error')}"
                )

        if not tools:
            warnings.append("No MCP tools were discovered from any configured server.")

        client = self._create_client()
        gemini_tools = build_gemini_tools(tools)

        config = types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            tools=gemini_tools or None,
            temperature=0.2,
        )

        contents: list[types.Content] = [
            types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        ]

        tools_used: list[str] = []
        collected_papers: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        latest_stats: dict[str, Any] | None = None
        final_answer = ""

        for _ in range(max_tool_steps):
            response = await client.aio.models.generate_content(
                model=self.settings.gemini_model,
                contents=contents,
                config=config,
            )

            function_calls = response.function_calls or []
            if not function_calls:
                final_answer = response.text or ""
                break

            candidate = response.candidates[0] if response.candidates else None
            if candidate and candidate.content:
                contents.append(candidate.content)

            function_response_parts: list[types.Part] = []
            for fc in function_calls:
                tool_name = fc.name or ""
                args = dict(fc.args) if fc.args else {}
                tools_used.append(tool_name)

                try:
                    result = await self.mcp_manager.call_tool(tool_name, args)
                    self._capture_artifacts(result, tool_name, collected_papers, seen_ids)
                    if tool_name.endswith("__compute_research_stats") and isinstance(result, dict):
                        latest_stats = result
                    payload = result if isinstance(result, dict) else {"result": result}
                except Exception as exc:
                    err_msg = f"Tool '{tool_name}' failed: {exc}"
                    warnings.append(err_msg)
                    payload = {"error": err_msg}

                function_response_parts.append(
                    types.Part.from_function_response(name=tool_name, response=payload)
                )

            contents.append(types.Content(role="user", parts=function_response_parts))
        else:
            warnings.append(
                f"Reached max_tool_steps ({max_tool_steps}) before Gemini produced a final answer."
            )

        return QueryResponse(
            answer=final_answer.strip() or "No answer was generated.",
            papers=collected_papers if include_raw_data else [],
            stats=latest_stats if include_raw_data else None,
            tools_used=tools_used,
            warnings=warnings,
        )

    @staticmethod
    def _capture_artifacts(
        result: Any,
        tool_name: str,
        collected_papers: list[dict[str, Any]],
        seen_ids: set[str],
    ) -> None:
        if not isinstance(result, dict):
            return
        candidates: list[dict[str, Any]] = []
        if isinstance(result.get("papers"), list):
            candidates.extend(p for p in result["papers"] if isinstance(p, dict))
        elif isinstance(result.get("paper"), dict):
            candidates.append(result["paper"])

        for paper in candidates:
            arxiv_id = str(paper.get("arxiv_id") or "")
            if arxiv_id and arxiv_id not in seen_ids:
                seen_ids.add(arxiv_id)
                collected_papers.append(paper)

