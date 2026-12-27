from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class LocalCache:
    """Lightweight SQLite cache for arXiv query results and a markdown notes log."""

    def __init__(self, db_path: str, notes_path: str) -> None:
        self.db_path = Path(db_path)
        self.notes_path = Path(notes_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.notes_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS paper_cache (
                    query_key TEXT PRIMARY KEY,
                    papers_json TEXT NOT NULL,
                    cached_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def set_papers(self, query_key: str, papers: list[dict[str, Any]]) -> dict[str, Any]:
        key = query_key.strip().lower()
        now = datetime.now(timezone.utc).isoformat()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO paper_cache (query_key, papers_json, cached_at)
                VALUES (?, ?, ?)
                ON CONFLICT(query_key) DO UPDATE SET
                    papers_json = excluded.papers_json,
                    cached_at = excluded.cached_at
                """,
                (key, json.dumps(papers), now),
            )
            conn.commit()
        return {"query_key": key, "cached_count": len(papers), "cached_at": now}

    def get_papers(self, query_key: str) -> dict[str, Any]:
        key = query_key.strip().lower()
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT papers_json, cached_at FROM paper_cache WHERE query_key = ?",
                (key,),
            ).fetchone()
        if not row:
            return {"found": False, "query_key": key, "papers": []}
        papers_json, cached_at = row
        papers = json.loads(papers_json)
        return {
            "found": True,
            "query_key": key,
            "cached_at": cached_at,
            "count": len(papers),
            "papers": papers,
        }

    def save_note(self, arxiv_id: str, title: str, note: str) -> dict[str, Any]:
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        entry = (
            f"\n## {title} (`{arxiv_id}`)\n"
            f"*Saved: {now}*\n\n"
            f"{note.strip()}\n\n---\n"
        )
        with self.notes_path.open("a", encoding="utf-8") as fh:
            fh.write(entry)
        return {
            "saved": True,
            "arxiv_id": arxiv_id,
            "notes_file": str(self.notes_path),
            "saved_at": now,
        }

