"""Chronological, permission-filtered pages for the memory library."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from collections import Counter
from collections.abc import Iterator

from ..knowledge import (
    EVIDENCE_ROLES,
    _batch_fetch_sources,
    _is_legacy_unapproved_ai_active,
    filter_authorized_source_ids,
    infer_knowledge_layer,
    is_dialogue_source,
)
from ..scope import ScopeRules, compute_rules_hash
from .workspace import Library, RequestError, identifier

_BATCH = 400
_RELATED_LIMIT = 12


def _visible_rows(
    conn: sqlite3.Connection, gid: str, rules: ScopeRules, candidates: bool,
) -> Iterator[tuple[str, str, bool, int]]:
    statuses = ("active", "candidate") if candidates else ("active",)
    placeholders = ",".join("?" for _ in statuses)
    ids = conn.execute(
        f"""SELECT knowledge_id FROM knowledge_items
            WHERE graph_id = ? AND status IN ({placeholders})
            ORDER BY COALESCE(NULLIF(updated_at, ''), created_at) DESC, rowid DESC""",
        (gid, *statuses),
    )
    while batch := ids.fetchmany(_BATCH):
        allowed = filter_authorized_source_ids(conn, gid, {row[0] for row in batch}, rules)
        if not allowed:
            continue
        ph = ",".join("?" for _ in allowed)
        metadata = {
            kid: (topic, status == "candidate" or _is_legacy_unapproved_ai_active(kind, status, notes), rev)
            for kid, topic, kind, status, rev, notes in conn.execute(
                f"""SELECT knowledge_id, topic, kind, status, revision,
                           CASE WHEN kind = 'ai_inference' AND status = 'active' THEN unverified_notes_json END
                    FROM knowledge_items WHERE graph_id = ? AND knowledge_id IN ({ph})""",
                (gid, *allowed),
            )
        }
        for (kid,) in batch:
            if kid in metadata:
                topic, pending, rev = metadata[kid]
                if candidates or not pending:
                    yield kid, topic, pending, rev


def _page_cards(conn: sqlite3.Connection, gid: str, ids: list[str]) -> list[dict]:
    from .memory import _card

    sources = _batch_fetch_sources(conn, gid, set(ids))
    cards = {}
    cursor = conn.cursor()
    cursor.row_factory = sqlite3.Row
    for start in range(0, len(ids), _BATCH):
        batch = ids[start:start + _BATCH]
        ph = ",".join("?" for _ in batch)
        for row in cursor.execute(
            f"""SELECT knowledge_id, topic, title, kind, status, revision, created_by, updated_by,
                       created_at, updated_at, substr(content, 1, 98) AS content,
                       conditions_json, exceptions_json, unverified_notes_json
                FROM knowledge_items WHERE graph_id = ? AND knowledge_id IN ({ph})""",
            (gid, *batch),
        ):
            item = dict(row)
            kid = item["knowledge_id"]
            notes = json.loads(item["unverified_notes_json"] or "[]")
            item["legacy_unapproved_ai"] = _is_legacy_unapproved_ai_active(item["kind"], item["status"], notes)
            item["layer"] = infer_knowledge_layer(item["topic"], notes, item["kind"], item["title"])
            item["conditions"] = json.loads(item["conditions_json"] or "[]")
            item["exceptions"] = json.loads(item["exceptions_json"] or "[]")
            item["source_page"] = sources[kid][0]["source_page"]
            item["evidence"] = [source for source in sources[kid] if source["role"] in EVIDENCE_ROLES]
            cards[kid] = _card(item)
    return [cards[kid] for kid in ids]


def related(lib: Library, kid: str) -> dict:
    """Rank all authorized formal memories by shared evidence first, then topic and recency."""
    kid = identifier(kid)
    with lib.reader() as conn:
        topics = {key: topic for key, topic, _, _ in _visible_rows(conn, lib.gid, lib.rules, False)}
        if kid not in topics:
            raise RequestError("knowledge_not_accessible")
        topic = topics.pop(kid)
        pages = {
            source["source_page"] for source in _batch_fetch_sources(conn, lib.gid, {kid})[kid]
            if source["role"] in ("primary", *EVIDENCE_ROLES) and not is_dialogue_source(source["source_page"])
        }
        shared, same_topic = [], []
        ordered = list(topics)
        for start in range(0, len(ordered), _BATCH):
            ids = ordered[start:start + _BATCH]
            sources = _batch_fetch_sources(conn, lib.gid, set(ids)) if pages else {}
            for key in ids:
                if any(s["role"] in ("primary", *EVIDENCE_ROLES) and s["source_page"] in pages
                       for s in sources.get(key, ())):
                    shared.append(key)
                elif topics[key] == topic and len(same_topic) < _RELATED_LIMIT:
                    same_topic.append(key)
            if len(shared) >= _RELATED_LIMIT or not pages and len(same_topic) == _RELATED_LIMIT:
                break
        cards = _page_cards(conn, lib.gid, (shared + same_topic)[:_RELATED_LIMIT])
        for card in cards:
            card["relation"] = "source" if card["id"] in shared else "topic"
        return {"items": cards}


def browse(lib: Library, *, candidates: bool = True, offset: int = 0, limit: int = 1000) -> dict:
    """Count visible rows across the entire snapshot and load previews only for this page."""
    from .memory import MAX_ITEMS

    if type(candidates) is not bool:
        raise RequestError("invalid_candidates")
    if type(offset) is not int or offset < 0:
        raise RequestError("invalid_offset")
    if type(limit) is not int or not 1 <= limit <= MAX_ITEMS:
        raise RequestError("invalid_limit")
    topics: Counter[str] = Counter()
    digest = hashlib.sha256()
    total = pending = 0
    page = []
    with lib.reader() as conn:
        rules = lib.rules
        for kid, topic, is_pending, rev in _visible_rows(conn, lib.gid, rules, candidates):
            digest.update(f"{kid}:{rev}:{is_pending}\n".encode())
            if offset <= total < offset + limit:
                page.append(kid)
            total += 1
            if is_pending:
                pending += 1
            else:
                topics[topic] += 1
        items = _page_cards(conn, lib.gid, page)
    next_offset = offset + len(items)
    return {
        "items": items, "more": next_offset < total, "nextOffset": next_offset,
        "scope": compute_rules_hash(rules),
        "total": total, "pending": pending, "snapshotId": digest.hexdigest(),
        "topics": [
            {"name": name, "count": count}
            for name, count in sorted(topics.items(), key=lambda pair: (-pair[1], pair[0]))
        ],
    }
