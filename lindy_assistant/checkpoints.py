"""Lightweight cross-Agent task checkpoints for seamless session/client handoff.

Stores compact JSON task state in <data_root>/checkpoints/<task_id>.json with:
- Cooperative file locking + atomic writes (no torn JSON or lost updates).
- Optimistic concurrency via integer `revision` (`expected_rev` check -> conflict error).
- Source staleness check against SQLite `catalog_state` (flags modified completed pages).
- Zero full chat transcripts or bulky note bodies stored.
"""
from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path

from .fsutil import atomic_write_json, file_lock
from .paths import StoragePaths

_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _checkpoints_dir(paths: StoragePaths) -> Path:
    return paths.data_root / "checkpoints"


def _validate_task_id(task_id: str) -> str:
    tid = task_id.strip()
    if not _SAFE_ID_RE.match(tid):
        raise ValueError("invalid_task_id")
    return tid


def _task_path(paths: StoragePaths, task_id: str) -> Path:
    return _checkpoints_dir(paths) / f"{_validate_task_id(task_id)}.json"


def _lock_path(paths: StoragePaths, task_id: str) -> Path:
    return _checkpoints_dir(paths) / f"{_validate_task_id(task_id)}.lock"


@contextmanager
def checkpoint_store(paths: StoragePaths) -> Iterator[sqlite3.Connection | None]:
    """Use the existing catalog for checks without initializing or migrating it."""
    if not paths.state_db.is_file():
        yield None
        return
    uri = paths.state_db.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as conn:
        yield conn


def _read_checkpoint_record(path: Path) -> dict[str, object]:
    """Reject damaged metadata before using it for ownership or permission checks."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("task_id") != _validate_task_id(path.stem):
        raise ValueError("invalid_checkpoint_identity")
    revision = data.get("revision")
    gid = data.get("graph_id")
    if type(revision) is not int or revision < 1 or not isinstance(gid, str) or not re.fullmatch(r"[^/\\:\x00]{1,64}", gid):
        raise ValueError("invalid_checkpoint_metadata")
    for key in ("completed_pages", "pending_pages", "knowledge_ids", "open_questions", "constraints"):
        values = data.get(key, [])
        if not isinstance(values, list) or not all(isinstance(item, str) for item in values):
            raise ValueError("invalid_checkpoint_list")
    fps = data.get("completed_fingerprints", {})
    if not isinstance(fps, dict) or not all(isinstance(fp, str) for fp in fps.values()):
        raise ValueError("invalid_checkpoint_fingerprints")
    return data


def _drops_restricted_sources(paths: StoragePaths, old: dict, new: dict) -> bool:
    """Removing references must not make mixed-source text readable again."""
    def pages(record: dict) -> set[str]:
        return set(record.get("completed_pages", ())) | set(record.get("pending_pages", ()))

    removed_pages = pages(old) - pages(new)
    removed_ids = set(old.get("knowledge_ids", ())) - set(new["knowledge_ids"])
    if not removed_pages and not removed_ids:
        return False
    removed = {
        "graph_id": old["graph_id"],
        "completed_pages": list(removed_pages),
        "knowledge_ids": list(removed_ids),
    }
    try:
        with checkpoint_store(paths) as conn:
            view = _apply_checkpoint_visibility(removed, paths, conn=conn)
    except sqlite3.Error:
        return True
    return bool(view.get("restricted_free_text"))


def save_checkpoint(
    paths: StoragePaths,
    task_id: str,
    *,
    graph_id: str,
    goal: str,
    topic: str = "",
    status: str = "in_progress",
    agent: str = "unknown",
    completed_pages: list[str] | None = None,
    pending_pages: list[str] | None = None,
    knowledge_ids: list[str] | None = None,
    open_questions: list[str] | None = None,
    constraints: list[str] | None = None,
    next_step: str = "",
    expected_rev: int | None = None,
    completed_fingerprints: dict[str, str] | None = None,
) -> tuple[bool, dict[str, object]]:
    """Save a graph-owned checkpoint and acknowledge the revision without returning its contents."""
    try:
        tid = _validate_task_id(task_id)
    except ValueError:
        return False, {"status": "invalid", "error": "invalid_task_id"}
    tp = _task_path(paths, tid)
    lp = _lock_path(paths, tid)

    def _uniq(items: list[str] | None, existing_items: list[str] | None = None) -> list[str]:
        if items is None:
            return list(existing_items or [])
        return list(dict.fromkeys(str(x).strip() for x in items if str(x).strip()))

    with file_lock(lp):
        existing: dict[str, object] = {}
        if tp.exists():
            try:
                existing = _read_checkpoint_record(tp)
            except (OSError, ValueError):
                return False, {"status": "invalid", "error": "checkpoint_unreadable"}
            if existing.get("task_id") != tid or existing.get("graph_id") != graph_id:
                return False, {"status": "conflict", "error": "checkpoint_owner_mismatch"}

        current_rev = int(existing.get("revision", 0)) if existing else 0
        if current_rev > 0 and expected_rev is None:
            return False, {
                "status": "conflict",
                "error": "expected_rev_required_for_update",
                "task_id": tid,
                "current_rev": current_rev,
                "last_updated_by": existing.get("updated_by", "unknown"),
            }
        if expected_rev is not None and expected_rev != current_rev:
            return False, {
                "status": "conflict",
                "error": "checkpoint_revision_conflict",
                "task_id": tid,
                "expected_rev": expected_rev,
                "current_rev": current_rev,
                "last_updated_by": existing.get("updated_by", "unknown"),
            }

        now = _now_iso()
        merged_fps = dict(existing.get("completed_fingerprints") or {}) if isinstance(existing.get("completed_fingerprints"), dict) else {}
        if completed_fingerprints:
            merged_fps.update({str(k): str(v) for k, v in completed_fingerprints.items()})

        record: dict[str, object] = {
            "task_id": tid,
            "graph_id": graph_id,
            "goal": goal or str(existing.get("goal", "")),
            "topic": topic if topic else str(existing.get("topic", "")),
            "status": status,
            "revision": current_rev + 1,
            "created_at": str(existing.get("created_at") or now),
            "created_by": str(existing.get("created_by") or (agent or "unknown")),
            "updated_at": now,
            "updated_by": agent or "unknown",
            "completed_pages": _uniq(completed_pages, existing.get("completed_pages")),  # type: ignore[arg-type]
            "pending_pages": _uniq(pending_pages, existing.get("pending_pages")),  # type: ignore[arg-type]
            "knowledge_ids": _uniq(knowledge_ids, existing.get("knowledge_ids")),  # type: ignore[arg-type]
            "open_questions": _uniq(open_questions, existing.get("open_questions")),  # type: ignore[arg-type]
            "constraints": _uniq(constraints, existing.get("constraints")),  # type: ignore[arg-type]
            "next_step": next_step if next_step else str(existing.get("next_step", "")),
            "completed_fingerprints": merged_fps,
        }
        if existing and _drops_restricted_sources(paths, existing, record):
            return False, {"status": "conflict", "error": "checkpoint_sources_restricted"}
        atomic_write_json(tp, record)
        return True, {key: record[key] for key in ("task_id", "graph_id", "revision", "updated_by", "updated_at", "status")}


def _apply_checkpoint_visibility(
    data: dict[str, object],
    paths: StoragePaths,
    *,
    conn: sqlite3.Connection | None = None,
    effective_rules=None,
) -> dict[str, object]:
    """Single authoritative privacy & permission filter shared by `show_checkpoint` and `list_checkpoints`.

    - Persisted rules are ALWAYS the ceiling (caller-supplied `effective_rules` can only narrow).
    - Corrupt or unexpectedly missing persisted rules fail closed (hide ALL pages, IDs & free text).
    - When ANY referenced page loses read access OR ANY referenced `knowledge_id` becomes inaccessible,
      mixed-source free-text fields (`goal`, `topic`, `next_step`, `open_questions`, `constraints`)
      are hidden as neutral placeholders (never relying on fake page-name string replacement).
    - Underlying raw JSON checkpoint file on disk is NEVER mutated.
    """
    from .knowledge import check_knowledge_visibility
    from .scope import (
        RulesUnavailableError,
        ScopeRules,
        can_catalog,
        can_read_body,
        classify_page,
        merge_rules,
        verified_rules,
    )

    out = dict(data)
    gid = str(out.get("graph_id", ""))

    def _hide_free_text(target: dict[str, object]) -> None:
        target["goal"] = "[restricted_free_text]"
        target["topic"] = ""
        target["next_step"] = "[restricted_free_text]"
        target["open_questions"] = []
        target["constraints"] = []
        target["restricted_free_text"] = True

    try:
        persisted_r = verified_rules(paths.data_root, gid)
    except RulesUnavailableError as exc:
        err_key = str(exc)
        out["completed_pages"] = []
        out["pending_pages"] = []
        out["completed_fingerprints"] = {}
        out["knowledge_ids"] = []
        _hide_free_text(out)
        out["rules_status"] = err_key
        out["warning"] = err_key
        out["stale_sources"] = []
        out["has_stale_sources"] = False
        return out

    if persisted_r is not None and effective_rules is not None:
        rules = merge_rules(persisted_r, effective_rules)
    else:
        rules = persisted_r or effective_rules or ScopeRules()

    free_text_restricted = False
    for field_name in ("completed_pages", "pending_pages"):
        kept: list[str] = []
        for p in out.get(field_name) or []:
            page = str(p)
            st = classify_page(page, rules)
            if not can_read_body(st):
                free_text_restricted = True
            if can_catalog(st):
                kept.append(page)
        out[field_name] = kept
    fps_orig = out.get("completed_fingerprints")
    if isinstance(fps_orig, dict):
        kept_fps: dict[str, str] = {}
        for k, v in fps_orig.items():
            if can_read_body(classify_page(str(k), rules)):
                kept_fps[str(k)] = str(v)
            else:
                free_text_restricted = True
        out["completed_fingerprints"] = kept_fps

    # Validate every referenced knowledge_id against live permissions & withdrawn/isolated state.
    raw_kids = out.get("knowledge_ids") or []
    if isinstance(raw_kids, list) and raw_kids:
        if conn is not None and gid:
            kept_kids: list[str] = []
            for raw_kid in raw_kids:
                kid_s = str(raw_kid).strip()
                if not kid_s:
                    continue
                ok_v, _r, _m = check_knowledge_visibility(
                    conn,
                    gid,
                    kid_s,
                    knowledge_dir=paths.knowledge_dir,
                    effective_rules=rules,
                    require_fresh_sources=False,
                    allow_superseded=True,
                    allow_stale_status=True,
                )
                if ok_v:
                    kept_kids.append(kid_s)
                else:
                    free_text_restricted = True
            out["knowledge_ids"] = kept_kids
        else:
            # Cannot verify knowledge_ids without a DB connection (cannot check core_pages removal,
            # revocation, withdrawn, or isolated state). Fail closed without consulting any default DB or env.
            out["knowledge_ids"] = []
            out["knowledge_ids_unverified"] = True
            free_text_restricted = True

    if free_text_restricted:
        _hide_free_text(out)

    stale_sources: list[str] = []
    fps = out.get("completed_fingerprints")
    if conn is not None and gid and isinstance(fps, dict) and fps:
        for page, saved_fp in sorted(fps.items()):
            row = conn.execute(
                "SELECT fingerprint, primary_fingerprint, status, scope_state FROM catalog_state WHERE graph_id = ? AND page = ?",
                (gid, page),
            ).fetchone()
            if row is None or row[3] not in ("core", "progressive") or row[2] in ("stale", "read_failed"):
                stale_sources.append(page)
            elif saved_fp and saved_fp not in (row[0] or "", row[1] or ""):
                stale_sources.append(page)
    out["stale_sources"] = stale_sources
    return out


def show_checkpoint(
    paths: StoragePaths,
    task_id: str,
    conn: sqlite3.Connection | None = None,
    effective_rules=None,
    *,
    graph_id: str | None = None,
) -> dict[str, object] | None:
    tp = _task_path(paths, task_id)
    if not tp.is_file():
        return None
    try:
        data = _read_checkpoint_record(tp)
        if data.get("task_id") != task_id.strip():
            return None
        if graph_id is not None and data.get("graph_id") != graph_id:
            return None
    except (OSError, ValueError):
        return None
    return _apply_checkpoint_visibility(data, paths, conn=conn, effective_rules=effective_rules)


def list_checkpoints(
    paths: StoragePaths,
    graph_id: str | None = None,
    *,
    conn: sqlite3.Connection | None = None,
    effective_rules=None,
) -> list[dict[str, object]]:
    cdir = _checkpoints_dir(paths)
    if not cdir.is_dir():
        return []
    out: list[dict[str, object]] = []
    for f in sorted(cdir.glob("*.json")):
        try:
            raw_data = _read_checkpoint_record(f)
        except (OSError, ValueError):
            continue
        if graph_id is not None and raw_data.get("graph_id") != graph_id:
            continue
        data = _apply_checkpoint_visibility(raw_data, paths, conn=conn, effective_rules=effective_rules)
        entry: dict[str, object] = {
            "task_id": data.get("task_id"),
            "graph_id": data.get("graph_id"),
            "goal": data.get("goal"),
            "topic": data.get("topic"),
            "status": data.get("status"),
            "revision": data.get("revision"),
            "updated_at": data.get("updated_at"),
            "updated_by": data.get("updated_by"),
            "completed_count": len(data.get("completed_pages") or []),
            "pending_count": len(data.get("pending_pages") or []),
            "next_step": data.get("next_step"),
        }
        if data.get("restricted_free_text"):
            entry["restricted_free_text"] = True
        if data.get("rules_status"):
            entry["rules_status"] = data["rules_status"]
        out.append(entry)
    return out
