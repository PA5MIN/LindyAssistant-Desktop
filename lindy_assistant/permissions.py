"""Publish a graph policy and bring its derived views up to date."""
from __future__ import annotations

import sqlite3
from contextlib import closing, nullcontext
from pathlib import Path

from .fsutil import LockBusyError, file_lock
from .knowledge import sync_rules_revocation
from .paths import StoragePaths
from .scope import (
    RulesUnavailableError, ScopeRules, compute_rules_hash, graph_rules_path,
    load_persisted_rules_checked, save_persisted_rules, verified_rules,
)
from .store import open_store


def _policy_writer(paths: StoragePaths) -> sqlite3.Connection:
    """Serialize policy publication with the scan's existing catalog write transaction."""
    conn = None
    try:
        conn = open_store(paths.state_db)
        conn.execute("BEGIN IMMEDIATE")
        return conn
    except sqlite3.OperationalError as exc:
        if conn is not None:
            conn.close()
        if "locked" in str(exc).lower() or "busy" in str(exc).lower():
            raise LockBusyError("catalog_busy") from exc
        raise


class ScanPolicy:
    """Reject a stale file walk and detect manual policy replacements during a scan."""

    def __init__(self, paths: StoragePaths, gid: str, persisted: ScopeRules | None):
        self.paths = paths
        self.gid = gid
        self.path = graph_rules_path(paths.data_root, gid)
        self.expected = compute_rules_hash(persisted)
        self.conn: sqlite3.Connection | None = None
        self._stamp: tuple[int, ...] | None = None
        self.check(full=True)

    def begin(self) -> sqlite3.Connection:
        with file_lock(self.path.with_suffix(".publish.lock")):
            self.conn = _policy_writer(self.paths)
            self.check(full=True)
            return self.conn

    def check(self, *, full: bool = False) -> None:
        try:
            try:
                stat = self.path.stat()
                stamp = (stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)
            except FileNotFoundError:
                stamp = None
            except OSError as exc:
                raise RulesUnavailableError("rules_unreadable") from exc
            if full or stamp != self._stamp:
                live = verified_rules(self.paths.data_root, self.gid)
                if compute_rules_hash(live) != self.expected:
                    raise LockBusyError("scan_rules_changed")
                self._stamp = stamp
        except (LockBusyError, RulesUnavailableError):
            if self.conn is not None:
                self.conn.close()
            raise


def publish_rules(paths: StoragePaths, gid: str, rules: ScopeRules,
                  *, expected_hash: str | None = None) -> tuple[Path, dict[str, int]]:
    from .prep import load_read_coverage, save_read_coverage

    with file_lock(graph_rules_path(paths.data_root, gid).with_suffix(".publish.lock")):
        previous, state = load_persisted_rules_checked(paths.data_root, gid)
        if expected_hash is not None and (state != "ok" or compute_rules_hash(previous) != expected_hash):
            raise ValueError("rules_conflict")
        writer = closing(_policy_writer(paths)) if paths.state_db.exists() else nullcontext()
        with writer as conn:
            path = save_persisted_rules(paths.data_root, gid, rules)
            if conn is not None:
                conn.execute(
                    "INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)",
                    (f"rules_persisted:{gid}", compute_rules_hash(rules)),
                )
                conn.commit()
            if (paths.cache_root / f"read_coverage_{gid}.json").is_file():
                save_read_coverage(paths, gid, load_read_coverage(paths, gid), rules)
            if compute_rules_hash(rules) != compute_rules_hash(previous):
                (paths.cache_root / f"page_index_{gid}.json").unlink(missing_ok=True)
            if conn is None:
                return path, {"isolated_items": 0, "redacted_topics": 0}
            return path, sync_rules_revocation(conn, paths.knowledge_dir, gid, rules)
