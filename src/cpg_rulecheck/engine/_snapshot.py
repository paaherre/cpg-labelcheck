"""Shared read-only SQLite snapshot access and provenance metadata helpers."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

DEFAULT_SNAPSHOT_PATH = Path(__file__).resolve().parents[3] / "data" / "snapshot_preview.sqlite"


def open_readonly(db_path: Path | None = None) -> tuple[sqlite3.Connection, Path]:
    """Open the SQLite regulatory snapshot in strict read-only URI mode."""
    target = db_path or DEFAULT_SNAPSHOT_PATH
    if not target.exists():
        raise FileNotFoundError(
            f"SQLite snapshot not found at {target}. Run `python scripts/normalize_preview.py` first."
        )
    uri = f"{target.resolve().as_uri()}?mode=ro"
    return sqlite3.connect(uri, uri=True), target


def get_snapshot_provenance(conn: sqlite3.Connection) -> dict[str, Any]:
    """Return manifest/snapshot metadata if the `_meta` table is present."""
    has_meta = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = '_meta'"
    ).fetchone()
    if not has_meta:
        return {}
    rows = conn.execute("SELECT key, value FROM _meta").fetchall()
    return {str(k): str(v) for k, v in rows}
