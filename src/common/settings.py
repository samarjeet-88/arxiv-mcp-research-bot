from __future__ import annotations

import json
import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()


class MCPServerConfig(BaseModel):
    transport: str = "stdio"
    enabled: bool = True
    description: str = ""
    command: str | None = None
    args: list[str] = Field(default_factory=list)
    env: dict[str, str] = Field(default_factory=dict)


class Settings(BaseModel):
    gemini_api_key: str = Field(default_factory=lambda: os.getenv("GEMINI_API_KEY", ""))
    gemini_model: str = Field(default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"))
    service_host: str = Field(default_factory=lambda: os.getenv("SERVICE_HOST", "127.0.0.1"))
    service_port: int = Field(default_factory=lambda: int(os.getenv("SERVICE_PORT", "8000")))
    local_data_dir: str = Field(default_factory=lambda: os.getenv("LOCAL_DATA_DIR", ".data"))
    local_cache_db: str = Field(
        default_factory=lambda: os.getenv("LOCAL_CACHE_DB", ".data/research_cache.db")
    )
    local_notes_file: str = Field(
        default_factory=lambda: os.getenv("LOCAL_NOTES_FILE", ".data/research_notes.md")
    )
    mcp_servers_config: str = Field(
        default_factory=lambda: os.getenv("MCP_SERVERS_CONFIG", "config/mcp_servers.json")
    )

    def load_mcp_servers(self) -> dict[str, MCPServerConfig]:
        config_path = Path(self.mcp_servers_config)
        if not config_path.exists():
            return {}
        raw = json.loads(config_path.read_text(encoding="utf-8"))
        servers_raw = raw.get("servers", {})
        return {name: MCPServerConfig(**cfg) for name, cfg in servers_raw.items()}


def get_settings() -> Settings:
    return Settings()
