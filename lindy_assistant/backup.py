"""Portable, WAL-safe backup, integrity verification, and safe restore (stdlib only).

Includes ONLY durable knowledge assets:
- state.db (taken via sqlite3.Connection.backup() — WAL-safe online snapshot)
- instance.json
- graphs.json (local paths will be re-bound on a new machine via graph-relocate)
- rules/*.json (persistent authorization/exclusion rules)
- checkpoints/*.json (cross-Agent task progress)

Explicitly EXCLUDES by default:
- config.json (machine-local tool paths and potential credentials)
- USER_TOOLS.md (only included when explicitly opted in via --include-user-tools, with secret scan)
- caches, logs, temp files, derived Markdown (rebuilt from SQLite on demand)
- original user note vaults and attachments
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import tempfile
import zipfile
import zlib
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from . import __schema_version__, __version__
from .fsutil import atomic_write_json, file_lock
from .paths import REPO_ROOT, StoragePaths, ensure_instance_id, is_inside_repo

BACKUP_FORMAT_VERSION = 1
_PRIVACY_WARNING = (
    "This archive contains personal knowledge, manual corrections, and authorization rules. "
    "Store it privately and NEVER commit it to any Git repository."
)
_PREF_QUERY_ALIASES_ENTRY = "preferences/query_aliases.json"
_PREF_USER_TOOLS_ENTRY = "preferences/USER_TOOLS.md"
_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("lindy_desktop_token", re.compile(r"lindy_mcp_[a-z0-9]{4,32}\.[a-f0-9]{32}\.[A-Za-z0-9_-]{43}")),
    ("private_key_block", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("openai_like_key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("github_token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    (
        "credential_assignment",
        re.compile(
            r"(?i)\b(?:api[_-]?key|access[_-]?token|auth[_-]?token|secret|password|passwd)\b"
            r"\s*[:=]\s*['\"]?(?!<|\$\{|example|placeholder|none|null|xxx)[A-Za-z0-9_./+\-]{8,}"
        ),
    ),
)


def _scan_text_for_secrets(text: str) -> list[dict[str, object]]:
    """Detect obvious credential patterns without ever echoing matched secret values."""
    findings: list[dict[str, object]] = []
    for line_no, line in enumerate(text.splitlines(), 1):
        for label, pat in _SECRET_PATTERNS:
            if pat.search(line):
                findings.append({"line": line_no, "pattern": label})
                break
    return findings


def _sanitize_query_aliases(qa: object) -> dict[str, object] | None:
    """Validate & sanitize legacy flat or scoped query_aliases dicts (never copies extra keys)."""
    if not isinstance(qa, dict):
        raise ValueError("query_aliases_must_be_object")
    cleaned: dict[str, object] = {}
    for k, v in qa.items():
        key = str(k).strip()
        if not key:
            continue
        if isinstance(v, list):
            vals = [str(item).strip() for item in v if isinstance(item, str) and str(item).strip()]
            if vals:
                cleaned[key] = vals
        elif isinstance(v, dict):
            entry: dict[str, object] = {}
            g_raw = v.get("global")
            if isinstance(g_raw, list):
                g_vals = [str(item).strip() for item in g_raw if isinstance(item, str) and str(item).strip()]
                if g_vals:
                    entry["global"] = g_vals
            t_raw = v.get("topics")
            if isinstance(t_raw, dict):
                t_clean: dict[str, list[str]] = {}
                for tk, tv in t_raw.items():
                    tkey = str(tk).strip()
                    if tkey and isinstance(tv, list):
                        t_vals = [str(item).strip() for item in tv if isinstance(item, str) and str(item).strip()]
                        if t_vals:
                            t_clean[tkey] = t_vals
                if t_clean:
                    entry["topics"] = t_clean
            if entry:
                cleaned[key] = entry
    return cleaned or None


def _extract_safe_query_aliases(config_file: Path) -> dict[str, object] | None:
    """Extract ONLY query_aliases from config.json (supports legacy flat list and scoped dicts).

    Never reads/exports tool paths, credentials, or any other config keys.
    """
    if not config_file.is_file():
        return None
    try:
        raw = json.loads(config_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"config_json_unreadable_for_aliases:{type(exc).__name__}") from exc
    if not isinstance(raw, dict):
        return None
    qa = raw.get("query_aliases")
    if qa is None:
        return None
    return _sanitize_query_aliases(qa)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _snapshot_schema(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
    if not row or not str(row[0]).isdecimal() or int(row[0]) < 1:
        raise ValueError("invalid_database_schema")
    version = int(row[0])
    if version > __schema_version__:
        raise ValueError("incompatible_future_schema")
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    required = {"catalog_state", "manual_corrections"}
    if version >= 4:
        required.update({"knowledge_items", "knowledge_sources", "dependencies", "block_index", "unresolved_refs"})
    if version >= 9:
        required.add("image_evidence")
    if version >= 10:
        required.add("knowledge_cues")
    if version >= 11:
        required.add("knowledge_cue_meta")
    if not required <= tables:
        raise ValueError("missing_database_tables")
    return version


def _validate_restored_tables(db: sqlite3.Connection) -> None:
    """Compare the migrated snapshot with the runtime's own durable schema."""
    from .store import _create_v4_tables, inspect_cue_meta_health

    if not inspect_cue_meta_health(db)[0]:
        raise ValueError("cue_meta_unavailable")
    with closing(sqlite3.connect(":memory:")) as reference:
        _create_v4_tables(reference, backfill_cue_meta=True)
        columns = "SELECT name, pk FROM pragma_table_info(?)"
        for table, in reference.execute("SELECT name FROM sqlite_master WHERE type='table'"):
            expected = set(reference.execute(columns, (table,)))
            if not expected.issubset(db.execute(columns, (table,))):
                raise ValueError("invalid_database_columns")


def export_backup(
    paths: StoragePaths,
    out_zip: Path,
    repo_root: Path = REPO_ROOT,
    *,
    include_query_aliases: bool = False,
    include_user_tools: bool = False,
) -> dict[str, object]:
    """Create a verified, WAL-safe portable archive of durable knowledge assets.

    Optional preferences (opt-in only; never packs the full config.json):
    - include_query_aliases: exports only sanitized `query_aliases` to preferences/query_aliases.json
    - include_user_tools: exports USER_TOOLS.md only after secret-pattern scanning
    """
    out_resolved = out_zip.resolve()
    if is_inside_repo(out_resolved, repo_root):
        raise ValueError(f"Refusing to write private backup inside repository: {out_resolved}")
    if out_resolved.exists() and not zipfile.is_zipfile(out_resolved):
        raise ValueError("backup_output_would_replace_non_archive")

    out_resolved.parent.mkdir(parents=True, exist_ok=True)
    instance_id = ensure_instance_id(paths)

    entries: dict[str, bytes] = {}
    included_preferences: list[str] = []
    skipped_preferences: list[str] = []

    if include_query_aliases:
        qa = _extract_safe_query_aliases(paths.config_file)
        if qa is not None:
            qa_text = json.dumps(qa, ensure_ascii=False, indent=2)
            hits = _scan_text_for_secrets(qa_text)
            if hits:
                raise ValueError(f"query_aliases_contains_secret_like_content:lines={[h['line'] for h in hits]}")
            entries[_PREF_QUERY_ALIASES_ENTRY] = qa_text.encode("utf-8")
            included_preferences.append("query_aliases")
        else:
            skipped_preferences.append("query_aliases:not_present")

    if include_user_tools:
        ut_path = paths.data_root / "USER_TOOLS.md"
        if ut_path.is_file():
            ut_text = ut_path.read_text(encoding="utf-8")
            hits = _scan_text_for_secrets(ut_text)
            if hits:
                summary = ",".join(f"L{h['line']}:{h['pattern']}" for h in hits)
                raise ValueError(f"user_tools_refused_secret_detected:{summary}")
            entries[_PREF_USER_TOOLS_ENTRY] = ut_text.encode("utf-8")
            included_preferences.append("user_tools_md")
        else:
            skipped_preferences.append("user_tools_md:not_present")

    with tempfile.TemporaryDirectory(prefix="lindy_bkp_") as tmp:
        tmp_dir = Path(tmp)

        def _read_durable_jsons() -> dict[str, bytes]:
            snap: dict[str, bytes] = {}
            for name in ("instance.json", "graphs.json"):
                fp = paths.data_root / name
                if fp.is_file():
                    snap[name] = fp.read_bytes()
            for subdir in ("rules", "checkpoints"):
                sdir = paths.data_root / subdir
                if sdir.is_dir():
                    for f in sorted(sdir.glob("*.json")):
                        snap[f"{subdir}/{f.name}"] = f.read_bytes()
            return snap

        # Cross-file consistency retry: verify durable JSON files did not mutate while snapshotting state.db.
        consistent = False
        db_schema_ver: int | None = None
        for _attempt in range(3):
            pre_json = _read_durable_jsons()
            db_bytes: bytes | None = None
            cur_db_ver: int | None = None
            if paths.state_db.is_file():
                snap_path = tmp_dir / "state.db"
                if snap_path.exists():
                    snap_path.unlink()
                try:
                    uri = paths.state_db.resolve().as_uri() + "?mode=ro"
                    with closing(sqlite3.connect(uri, uri=True, timeout=10.0)) as src:
                        with closing(sqlite3.connect(snap_path)) as dst:
                            src.backup(dst)
                            cur_db_ver = _snapshot_schema(dst)
                except sqlite3.Error as exc:
                    raise ValueError("invalid_database_snapshot") from exc
                db_bytes = snap_path.read_bytes()
            post_json = _read_durable_jsons()
            if pre_json == post_json:
                if db_bytes is not None:
                    entries["state.db"] = db_bytes
                entries.update(post_json)
                db_schema_ver = cur_db_ver
                consistent = True
                break
        if not consistent:
            raise ValueError("backup_concurrent_modification_retry")

    rules_digests = {
        rel: _sha256_bytes(blob)
        for rel, blob in sorted(entries.items())
        if rel.startswith("rules/") and rel.endswith(".json")
    }

    excluded_items = ["config.json", "cache", "logs", "derived_markdown", "original_notes"]
    if "user_tools_md" not in included_preferences:
        excluded_items.append("USER_TOOLS.md")

    manifest: dict[str, object] = {
        "format_version": BACKUP_FORMAT_VERSION,
        "app_version": __version__,
        "schema_version": __schema_version__,
        "db_schema_version": db_schema_ver if db_schema_ver is not None else __schema_version__,
        "instance_id": instance_id,
        "created_at": _now_iso(),
        "privacy_warning": _PRIVACY_WARNING,
        "excluded": excluded_items,
        "rules_digests": rules_digests,
        "files": {
            rel: {"sha256": _sha256_bytes(blob), "size_bytes": len(blob)}
            for rel, blob in sorted(entries.items())
        },
    }
    if included_preferences:
        manifest["included_preferences"] = included_preferences

    # Atomic archive creation
    fd, tmp_zip_name = tempfile.mkstemp(prefix=".lindy_backup_", suffix=".zip.tmp", dir=str(out_resolved.parent))
    os.close(fd)
    tmp_zip = Path(tmp_zip_name)
    try:
        with zipfile.ZipFile(tmp_zip, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            for rel, blob in sorted(entries.items()):
                zf.writestr(rel, blob)
            zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"))
        ok, validation = verify_backup(tmp_zip)
        if not ok:
            raise ValueError(f"backup_validation_failed:{validation['status']}")
        os.replace(str(tmp_zip), str(out_resolved))
    finally:
        if tmp_zip.exists():
            try:
                tmp_zip.unlink()
            except OSError:
                pass

    result: dict[str, object] = {
        "ok": True,
        "archive": str(out_resolved),
        "format_version": BACKUP_FORMAT_VERSION,
        "schema_version": __schema_version__,
        "instance_id": instance_id,
        "file_count": len(entries),
        "included_preferences": included_preferences,
        "privacy_warning": _PRIVACY_WARNING,
    }
    if skipped_preferences:
        result["skipped_preferences"] = skipped_preferences
    return result


def _is_member(name: str) -> bool:
    if name in {"state.db", "instance.json", "graphs.json", _PREF_QUERY_ALIASES_ENTRY, _PREF_USER_TOOLS_ENTRY}:
        return True
    return re.fullmatch(r"(rules|checkpoints)/[^/\\:\x00]+\.json", name) is not None


def _stage_files(zf: zipfile.ZipFile, stage: Path) -> tuple[bool, dict[str, object]]:
    names = set(zf.namelist())
    if "manifest.json" not in names:
        return False, {"status": "invalid_archive", "error": "missing_manifest"}
    if len(names) != len(zf.infolist()):
        return False, {"status": "invalid_archive", "error": "duplicate_members"}
    manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
    if not isinstance(manifest, dict):
        return False, {"status": "invalid_archive", "error": "invalid_manifest"}
    fmt = manifest.get("format_version")
    sver = manifest.get("schema_version")
    db_ver = manifest.get("db_schema_version", sver)
    if any(type(v) is not int or v <= 0 for v in (fmt, sver, db_ver)):
        return False, {"status": "invalid_archive", "error": "invalid_manifest_version"}
    if fmt != BACKUP_FORMAT_VERSION:
        return False, {"status": "unsupported_format_version", "format_version": fmt}
    if max(sver, db_ver) > __schema_version__:
        return False, {
            "status": "incompatible_future_schema",
            "archive_schema": max(sver, db_ver),
            "current_schema": __schema_version__,
        }

    files = manifest.get("files")
    if not isinstance(files, dict) or "instance.json" not in files:
        return False, {"status": "invalid_archive", "error": "invalid_files_manifest"}

    missing: list[str] = []
    corrupted: list[str] = []
    unsafe: list[str] = []
    for rel, meta in files.items():
        if not _is_member(rel):
            unsafe.append(rel)
            continue
        if rel not in names:
            missing.append(rel)
            continue
        blob = zf.read(rel)
        if not isinstance(meta, dict) or _sha256_bytes(blob) != meta.get("sha256") or meta.get("size_bytes", len(blob)) != len(blob):
            corrupted.append(rel)
            continue
        dest = stage / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as f:
            f.write(blob)
    if "rules_digests" in manifest:
        digests = {name: meta["sha256"] for name, meta in files.items()
                   if name.startswith("rules/") and isinstance(meta, dict) and "sha256" in meta}
        if manifest["rules_digests"] != digests:
            corrupted.append("rules_digests")
    if unsafe or missing or corrupted or names != set(files) | {"manifest.json"}:
        return False, {
            "status": "integrity_failed",
            "unsafe_paths": unsafe,
            "missing_files": missing,
            "corrupted_files": corrupted,
        }
    return True, manifest


def _graph_key(value: object) -> str:
    if not isinstance(value, str) or not 1 <= len(value) <= 64 or not _is_member(f"rules/{value}.json"):
        raise ValueError("invalid_graph_id")
    return value


def _prepare_preferences(stage: Path) -> list[str]:
    restored: list[str] = []
    qa_path = stage / _PREF_QUERY_ALIASES_ENTRY
    if qa_path.is_file():
        qa = _sanitize_query_aliases(json.loads(qa_path.read_text(encoding="utf-8")))
        if qa:
            atomic_write_json(stage / "config.json", {"schema_version": 1, "query_aliases": qa})
            restored.append("query_aliases")
        qa_path.unlink()
    tools = stage / _PREF_USER_TOOLS_ENTRY
    if tools.is_file():
        tools.rename(stage / "USER_TOOLS.imported.md")
        restored.append("user_tools_imported_pending_review")
    if (stage / "preferences").exists():
        (stage / "preferences").rmdir()
    return restored


def _stage_graphs(stage: Path) -> list[str]:
    from .checkpoints import _read_checkpoint_record
    from .fsutil import atomic_write_text
    from .scope import _policy_marker, load_persisted_rules_checked

    for checkpoint in (stage / "checkpoints").glob("*.json"):
        _read_checkpoint_record(checkpoint)
    for rules in (stage / "rules").glob("*.json"):
        key = _graph_key(rules.stem)
        if load_persisted_rules_checked(stage, key)[1] != "ok":
            raise ValueError("rules_unreadable")
        atomic_write_text(_policy_marker(stage, key), "1\n")
    path = stage / "graphs.json"
    names: list[str] = []
    if path.is_file():
        registry = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(registry, dict) or not isinstance(registry.get("graphs"), list):
            raise ValueError("invalid_graph_registry")
        for graph in registry["graphs"]:
            if not isinstance(graph, dict):
                raise ValueError("invalid_graph_entry")
            gid = _graph_key(graph.get("graph_id"))
            graph["binding_verified"] = False
            names.append(str(graph.get("name") or gid))
        atomic_write_json(path, registry)
    return names


def _rebuild_topics(stage: Path, manifest: dict[str, object]) -> int:
    from .knowledge import render_l2_markdown
    from .scope import RulesUnavailableError, verified_rules
    from .store import open_store

    db_path = stage / "state.db"
    if not db_path.is_file():
        return 0
    with closing(sqlite3.connect(db_path)) as db:
        if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise ValueError("sqlite_corrupt")
        version = _snapshot_schema(db)
        if int(manifest.get("db_schema_version", version)) != version:
            raise ValueError("database_schema_mismatch")

    with closing(open_store(db_path) if version < __schema_version__ else sqlite3.connect(db_path)) as db:
        _validate_restored_tables(db)
        pairs = db.execute("SELECT DISTINCT graph_id, topic FROM knowledge_items").fetchall()
        gids = {_graph_key(gid) for gid, _ in pairs}
        for (key,) in db.execute("SELECT key FROM meta WHERE key GLOB 'rules_persisted:*' AND value <> ''"):
            gids.add(_graph_key(key.split(":", 1)[1]))
        try:
            rules = {gid: verified_rules(stage, gid) for gid in gids}
        except RulesUnavailableError as exc:
            raise ValueError(str(exc)) from exc
        visible_topics = 0
        for gid, topic in pairs:
            view = render_l2_markdown(db, stage / "knowledge", gid, topic, effective_rules=rules[gid])
            if view.stat().st_size:
                visible_topics += 1
            else:
                view.unlink()
        return visible_topics


def _stage_backup(archive_path: Path, stage: Path) -> tuple[bool, dict[str, object]]:
    """Validate and prepare the same bytes in a private directory before publication."""
    if not archive_path.is_file():
        return False, {"status": "archive_not_found", "error": str(archive_path)}
    try:
        with zipfile.ZipFile(archive_path, mode="r") as zf:
            ok, manifest = _stage_files(zf, stage)
            if not ok:
                return False, manifest
        instance = json.loads((stage / "instance.json").read_text(encoding="utf-8"))
        if not isinstance(instance, dict) or not instance.get("instance_id") or instance["instance_id"] != manifest.get("instance_id"):
            raise ValueError("instance_mismatch")
        for subdir in ("knowledge", "corrections", "backups"):
            (stage / subdir).mkdir(exist_ok=True)
        unverified = _stage_graphs(stage)
        restored_preferences = _prepare_preferences(stage)
        rebuilt = _rebuild_topics(stage, manifest)
        return True, {
            "status": "verified",
            "format_version": int(manifest["format_version"]),
            "schema_version": int(manifest["schema_version"]),
            "app_version": manifest.get("app_version"),
            "instance_id": manifest.get("instance_id"),
            "file_count": len(manifest["files"]),
            "included_preferences": list(manifest.get("included_preferences") or []),
            "created_at": manifest.get("created_at"),
            "privacy_warning": manifest.get("privacy_warning", _PRIVACY_WARNING),
            "unverified_graphs": unverified,
            "restored_preferences": restored_preferences,
            "rebuilt_topics": rebuilt,
        }
    except (zipfile.BadZipFile, zlib.error, EOFError, OSError, ValueError, TypeError, RuntimeError, sqlite3.Error) as exc:
        code = str(exc) if isinstance(exc, ValueError) and re.fullmatch("[a-z_]+", str(exc)) else type(exc).__name__
        status = code if code in {"incompatible_future_schema", "sqlite_corrupt"} else "invalid_archive"
        return False, {"status": status, "error": code, "errors": [code]}


def verify_backup(archive_path: Path) -> tuple[bool, dict[str, object]]:
    """Trial-restore the archive in private temporary storage, including derived views."""
    with tempfile.TemporaryDirectory(prefix="lindy_ver_") as tmp:
        ok, result = _stage_backup(archive_path, Path(tmp))
        for key in ("unverified_graphs", "restored_preferences", "rebuilt_topics"):
            result.pop(key, None)
        return ok, result


def restore_backup(
    archive_path: Path,
    target_data_root: Path,
    *,
    force: bool = False,
    repo_root: Path = REPO_ROOT,
) -> tuple[bool, dict[str, object]]:
    """Publish a complete staged store into a new or empty directory."""
    target = target_data_root.resolve()
    if is_inside_repo(target, repo_root):
        return False, {"status": "refused_inside_repo", "error": str(target)}

    def result(ok: bool, payload: dict[str, object]) -> tuple[bool, dict[str, object]]:
        if force:
            payload["warnings"] = ["deprecated_force_flag_ignored:backup-restore only restores into an empty directory"]
            payload["deprecated_flag_ignored"] = "--force is deprecated and ignored; non-empty directory overwrite is permanently disabled."
        return ok, payload

    def occupied() -> bool:
        return target.exists() and (not target.is_dir() or any(target.iterdir()))

    not_empty = {
        "status": "target_not_empty",
        "target": str(target),
        "error": "restore_requires_empty_directory_switch_after_verify",
        "hint": "Choose a new empty directory, verify the restored data, then switch.",
    }
    try:
        if occupied():
            return result(False, not_empty)
        if not archive_path.is_file():
            return result(False, {"status": "archive_not_found", "error": str(archive_path)})
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".lindy_restore_", dir=target.parent) as tmp:
            stage = Path(tmp) / "data"
            stage.mkdir(mode=0o700)
            ok, info = _stage_backup(archive_path, stage)
            if not ok:
                return result(False, info)
            with file_lock(target.parent / f".{target.name}.restore.lock"):
                if occupied():
                    return result(False, not_empty)
                # Windows cannot rename over an empty directory. rmdir refuses non-empty targets.
                windows_empty = os.name == "nt" and target.exists()
                if windows_empty:
                    target.rmdir()
                try:
                    stage.rename(target)
                except OSError:
                    if windows_empty:
                        target.mkdir(exist_ok=True)
                    raise
    except OSError as exc:
        return result(False, {"status": "restore_failed", "error": type(exc).__name__})

    next_steps = [
        "Run graph-list to inspect restored graphs.",
        "Run graph-relocate --name <NAME> --path <NEW_DIR> to verify each restored graph before use.",
        "Reconfigure local tool paths with tool-set if needed.",
    ]
    if "user_tools_imported_pending_review" in info["restored_preferences"]:
        next_steps.append(
            "Review USER_TOOLS.imported.md manually before renaming it to USER_TOOLS.md. "
            "No tools were auto-enabled."
        )
    info["status"] = "restored"
    info["target_data_root"] = str(target)
    info["next_steps"] = next_steps
    return result(True, info)
