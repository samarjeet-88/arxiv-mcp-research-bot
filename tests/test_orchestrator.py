from __future__ import annotations

from src.service.orchestrator import sanitize_json_schema


def test_sanitize_nullable_anyof() -> None:
    schema = {
        "anyOf": [{"type": "string"}, {"type": "null"}],
        "description": "Optional arXiv category.",
    }
    cleaned = sanitize_json_schema(schema)
    assert cleaned["type"] == "string"
    assert cleaned["nullable"] is True
    assert cleaned["description"] == "Optional arXiv category."


def test_sanitize_strips_unsupported_keys() -> None:
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "query": {"type": "string", "title": "Query"},
        },
        "required": ["query"],
    }
    cleaned = sanitize_json_schema(schema)
    assert "$schema" not in cleaned
    assert "additionalProperties" not in cleaned
    assert "title" not in cleaned["properties"]["query"]
    assert cleaned["required"] == ["query"]

