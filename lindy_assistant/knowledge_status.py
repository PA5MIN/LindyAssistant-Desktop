"""Keep approval separate from evidence freshness within schema v11."""
from __future__ import annotations

import json
import sqlite3

USER_APPROVAL_NOTE_MARKER = "approval:user_approved"


def approved(notes: list[str] | str | None) -> bool:
    if isinstance(notes, str):
        try:
            notes = json.loads(notes)
        except json.JSONDecodeError:
            return False
    return isinstance(notes, list) and USER_APPROVAL_NOTE_MARKER in notes


def mark_stale(conn: sqlite3.Connection, kid: str) -> bool:
    """Remember candidate status even when a Python caller chose a regular knowledge kind."""
    conn.execute(
        """INSERT OR IGNORE INTO meta (key, value)
           SELECT 'stale_candidate:' || knowledge_id, '1' FROM knowledge_items
           WHERE knowledge_id = ? AND status = 'candidate' AND kind != 'candidate'""",
        (kid,),
    )
    return bool(conn.execute(
        "UPDATE knowledge_items SET status = 'stale' WHERE knowledge_id = ? AND status IN ('active', 'candidate')",
        (kid,),
    ).rowcount)


def stale_partition(conn: sqlite3.Connection, kid: str, kind: str, notes: list[str] | str | None) -> str:
    if kind == "candidate" or (kind == "ai_inference" and not approved(notes)):
        return "candidate"
    if conn.execute("SELECT 1 FROM meta WHERE key = ?", ("stale_candidate:" + kid,)).fetchone():
        return "candidate"
    return "active"


def clear_stale_marker(conn: sqlite3.Connection, kid: str) -> None:
    conn.execute("DELETE FROM meta WHERE key = ?", ("stale_candidate:" + kid,))
