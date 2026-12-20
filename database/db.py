"""SQLite persistence layer for research history."""

from __future__ import annotations

from contextlib import closing
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any


def init_db(db_path: Path) -> None:
    """Initialize the SQLite database and create the research_history table."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(db_path)) as conn:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS research_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    topic TEXT NOT NULL,
                    depth TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    report_markdown TEXT NOT NULL,
                    source_urls TEXT NOT NULL,
                    plan_json TEXT NOT NULL
                )
                """
            )


def save_research(
    db_path: Path,
    topic: str,
    depth: str,
    summary: str,
    report_markdown: str,
    source_urls: list[dict[str, str]] | list[str],
    plan: dict[str, Any] | None = None,
) -> int:
    """Save a completed research session and return its record ID."""
    init_db(db_path)
    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with closing(sqlite3.connect(db_path)) as conn:
        with conn:
            cursor = conn.execute(
                """
                INSERT INTO research_history (
                    topic, depth, created_at, summary, report_markdown, source_urls, plan_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    topic,
                    depth,
                    created_at,
                    summary,
                    report_markdown,
                    json.dumps(source_urls, ensure_ascii=False),
                    json.dumps(plan or {}, ensure_ascii=False),
                ),
            )
            return int(cursor.lastrowid)


def get_all_research(db_path: Path) -> list[dict[str, Any]]:
    """Return all saved research sessions ordered from newest to oldest."""
    init_db(db_path)
    with closing(sqlite3.connect(db_path)) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT id, topic, depth, created_at, summary, report_markdown, source_urls, plan_json
            FROM research_history
            ORDER BY id DESC
            """
        ).fetchall()

    results: list[dict[str, Any]] = []
    for row in rows:
        results.append(
            {
                "id": row["id"],
                "topic": row["topic"],
                "depth": row["depth"],
                "created_at": row["created_at"],
                "summary": row["summary"],
                "report_markdown": row["report_markdown"],
                "source_urls": _safe_json_loads(row["source_urls"], []),
                "plan": _safe_json_loads(row["plan_json"], {}),
            }
        )
    return results


def get_research_by_id(db_path: Path, record_id: int) -> dict[str, Any] | None:
    """Fetch a single research session by its ID."""
    init_db(db_path)
    with closing(sqlite3.connect(db_path)) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            """
            SELECT id, topic, depth, created_at, summary, report_markdown, source_urls, plan_json
            FROM research_history
            WHERE id = ?
            """,
            (record_id,),
        ).fetchone()

    if row is None:
        return None

    return {
        "id": row["id"],
        "topic": row["topic"],
        "depth": row["depth"],
        "created_at": row["created_at"],
        "summary": row["summary"],
        "report_markdown": row["report_markdown"],
        "source_urls": _safe_json_loads(row["source_urls"], []),
        "plan": _safe_json_loads(row["plan_json"], {}),
    }


def delete_research(db_path: Path, record_id: int) -> bool:
    """Delete a research session by its ID. Returns True if a row was deleted."""
    init_db(db_path)
    with closing(sqlite3.connect(db_path)) as conn:
        with conn:
            cursor = conn.execute("DELETE FROM research_history WHERE id = ?", (record_id,))
            return cursor.rowcount > 0


def _safe_json_loads(raw: str, default: Any) -> Any:
    try:
        return json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return default
