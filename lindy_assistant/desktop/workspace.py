"""A workspace pins one storage instance and one graph. Only the desktop can add one."""
from __future__ import annotations

import hashlib
import io
import json
import re
import stat
import uuid
from contextlib import closing, contextmanager, redirect_stdout
from dataclasses import dataclass, replace
from pathlib import Path

from ..fsutil import atomic_write_json, file_lock
from ..graphs import load_registry, register_graph, relocate_graph
from ..parser import validate_graph_dir
from ..paths import StoragePaths, ensure_dirs, ensure_instance_id, read_instance_id, resolve_paths
from ..scope import ScopeRules, save_persisted_rules, verified_rules
from ..store import open_retrieval_store, open_store


class RequestError(ValueError):
    """A short, non-sensitive error code suitable for any local client."""


def text(value: object, limit: int = 180, *, optional: bool = False) -> str:
    if not isinstance(value, str) or "\x00" in value or len(value) > limit:
        raise RequestError("invalid_text")
    value = value.strip()
    if not value and not optional:
        raise RequestError("required")
    return value


def identifier(value: object) -> str:
    if not isinstance(value, str) or len(value) != 36:
        raise RequestError("invalid_id")
    try:
        if str(uuid.UUID(value)) == value:
            return value
    except ValueError:
        pass
    raise RequestError("invalid_id")


def directory(home: Path, key: str) -> Path:
    if not isinstance(key, str) or not re.fullmatch(r"demo|personal|[a-f0-9]{32}", key):
        raise RequestError("unknown_workspace")
    return home / "libraries" / key


def graph_identity(graph: Path) -> str:
    """A previously approved pathname alone does not identify a re-mounted notebook."""
    try:
        if graph.is_symlink() or graph.resolve(strict=True) != graph:
            raise RequestError("graph_unavailable")
        info = graph.stat()
        if not stat.S_ISDIR(info.st_mode):
            raise RequestError("graph_unavailable")
        marker = graph / ".lindy_graph_id"
        key = b""
        if marker.is_symlink():
            raise RequestError("invalid_graph")
        if marker.exists():
            marker_info = marker.stat()
            if marker_info.st_size > 4096 or not stat.S_ISREG(marker_info.st_mode):
                raise RequestError("invalid_graph")
            key = marker.read_bytes()
        birth = getattr(info, "st_birthtime", None)
        native = json.dumps([str(graph), info.st_dev, info.st_ino, birth])
        return hashlib.sha256(native.encode() + b"\0" + key).hexdigest()
    except (OSError, RuntimeError) as exc:
        raise RequestError("graph_unavailable") from exc


def selected_graph(home: Path, graph: Path) -> Path:
    try:
        resolved = graph.resolve(strict=True)
        validate_graph_dir(resolved)
    except (ValueError, OSError, RuntimeError) as exc:
        raise RequestError("invalid_graph") from exc
    if resolved.is_relative_to(home.resolve()) or home.resolve().is_relative_to(resolved):
        raise RequestError("invalid_graph")
    return resolved


@dataclass(frozen=True)
class Library:
    home: Path
    key: str
    name: str
    paths: StoragePaths
    graph: Path
    gid: str
    external: bool
    pin: str

    @property
    def rules(self) -> ScopeRules:
        rules = verified_rules(self.paths.data_root, self.gid)
        if rules is None:
            raise RequestError("rules_missing_unexpectedly")
        return rules

    @property
    def connected(self) -> bool:
        try:
            return bool(self.pin) and graph_identity(self.graph) == self.pin
        except RequestError:
            return False

    def require_connected(self):
        if not self.connected:
            raise RequestError("graph_unavailable")

    def save_metadata(self):
        atomic_write_json(directory(self.home, self.key) / "library.json", {
            "name": self.name, "graph": self.gid, "instance": read_instance_id(self.paths),
            "external": self.external, "pin": self.pin,
        })

    @contextmanager
    def reader(self):
        rules = self.rules
        with closing(open_retrieval_store(self.paths.state_db)) as conn:
            conn.execute("BEGIN")
            yield conn
            if self.rules != rules:
                raise RequestError("rules_changed_during_browse")

    def command(self, verb: str, *args: str) -> dict:
        """Invoke shared validators with fixed workspace context in a single-request process."""
        from ..__main__ import main

        if verb not in {"scan", "rules-set", "read", "ingest", "correct", "retract", "task-show",
                        "task-save", "task-list", "resume"}:
            raise RequestError("unknown_action")
        self.require_connected()
        output = io.StringIO()
        with redirect_stdout(output):
            try:
                rc = main([verb, "--data-root", str(self.paths.data_root), "--graph", self.gid, *args, "--json"])
            except SystemExit as exc:
                raise RequestError("invalid_arguments") from exc
        self.require_connected()
        result = json.loads(output.getvalue())
        if verb == "scan" and rc == 3:
            return result
        if rc or not result.get("ok"):
            error = (result.get("error") or result.get("result") or result.get("checkpoint")
                     or result.get("status") or "operation_failed")
            if isinstance(error, dict):
                error = error.get("error", "operation_failed")
            raise RequestError(str(error).split(":")[0])
        return result


def catalog(home: Path) -> list[dict]:
    result = []
    for meta in sorted((home / "libraries").glob("*/library.json")):
        try:
            entry = json.loads(meta.read_text(encoding="utf-8"))
            key = meta.parent.name
            directory(home, key)
            result.append({"key": key, "name": entry["name"], "external": entry["external"]})
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return result


def resolve(home: Path, key: str) -> Library:
    folder = directory(home, key)
    meta_path = folder / "library.json"
    if not meta_path.is_file():
        raise RequestError("unknown_workspace")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    paths = resolve_paths(folder / "store")
    if not paths.state_db.is_file() or not meta.get("instance") or read_instance_id(paths) != meta["instance"]:
        raise RequestError("workspace_changed")
    entries = [g for g in load_registry(paths)["graphs"] if g.get("graph_id") == meta["graph"]]
    if len(entries) != 1 or not entries[0].get("binding_verified"):
        raise RequestError("graph_binding_unverified")
    entry = entries[0]
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", entry["graph_id"]):
        raise RequestError("invalid_graph")
    return Library(home, key, meta["name"], paths, Path(entry["path"]), meta["graph"], meta["external"],
                   meta.get("pin", ""))


def reconnect(lib: Library, graph: Path) -> Library:
    if not lib.external:
        raise RequestError("invalid_graph")
    selected = selected_graph(lib.home, graph)
    pin = graph_identity(selected)
    with file_lock(directory(lib.home, lib.key) / ".metadata.lock"):
        current = resolve(lib.home, lib.key)
        ok, _ = relocate_graph(current.paths, current.gid, selected)
        if not ok:
            raise RequestError("graph_identity_mismatch")
        new = replace(current, graph=selected, pin=pin)
        new.require_connected()
        new.save_metadata()
    new.command("scan")
    return new


def create(home: Path, name: str, key: str | None = None, graph: Path | None = None,
           *, exclusions: list[str] | None = None) -> Library:
    name = text(name, 60)
    key = key or uuid.uuid4().hex
    folder = directory(home, key)
    if graph is not None:
        graph = selected_graph(home, graph)
    with file_lock(folder.parent / f".{key}.create.lock", stale_seconds=300):
        if (folder / "library.json").exists():
            return resolve(home, key)
        if folder.exists() and any(folder.iterdir()):
            raise RequestError("library_metadata_missing")
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        external = graph is not None
        if graph is None:
            graph = (folder / "notes").resolve()
            (graph / "pages").mkdir(parents=True)
        allow = []
        if key == "demo":
            from .sample import BOOKS, write_notes
            write_notes(graph)
            allow = [book for _, book, _ in BOOKS]
        pin = graph_identity(graph)
        paths = resolve_paths(folder / "store")
        ensure_dirs(paths)
        instance = ensure_instance_id(paths)
        rules = ScopeRules(core_pages=allow, exclude_pages=exclusions or [])
        entry = register_graph(paths, graph, name=name, set_default=True, initial_rules=rules)
        gid = str(entry["graph_id"])
        lib = Library(home, key, name, paths, graph, gid, external, pin)
        save_persisted_rules(paths.data_root, gid, rules)
        with closing(open_store(paths.state_db)):
            pass
        lib.command("scan")
        if key == "demo":
            from .sample import seed
            seed(lib)
        if read_instance_id(paths) != instance:
            raise RequestError("workspace_changed")
        lib.save_metadata()
        return lib


def select(home: Path, key: str | None = None) -> Library:
    state = home / "active.json"
    store_selection = key is not None or not state.is_file()
    if key is None:
        try:
            key = "demo" if store_selection else text(json.loads(state.read_text(encoding="utf-8"))["key"])
        except (ValueError, OSError, KeyError, TypeError) as exc:
            raise RequestError("selection_unreadable") from exc
    if key in ("demo", "personal") and not (directory(home, key) / "library.json").exists():
        lib = create(home, "灵感手记" if key == "demo" else "我的记忆", key)
    else:
        lib = resolve(home, key)
    if store_selection:
        with lib.reader():
            _ = lib.rules
        atomic_write_json(state, {"key": key})
    return lib
