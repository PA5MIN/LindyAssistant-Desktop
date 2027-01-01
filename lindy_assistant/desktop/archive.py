"""Back up durable data. Never export client tokens or restore over a live workspace."""
from __future__ import annotations

import json
import shutil
import uuid
import zipfile
from contextlib import closing
from pathlib import Path

from ..backup import export_backup, restore_backup, verify_backup
from ..graphs import load_registry, relocate_graph, save_registry
from ..knowledge import DIALOGUE_SOURCE_PAGE
from ..paths import read_instance_id, resolve_paths
from ..scope import verified_rules
from ..store import open_retrieval_store
from .workspace import Library, RequestError, catalog, directory, graph_identity, resolve, selected_graph, text


def _check_archive(path: Path) -> None:
    if path.suffix.lower() != ".zip" or not path.is_file():
        raise RequestError("invalid_archive")
    try:
        with zipfile.ZipFile(path) as zf:
            if sum(item.file_size for item in zf.infolist()) > 512 * 1024**2:
                raise RequestError("archive_too_large")
    except zipfile.BadZipFile as exc:
        raise RequestError("invalid_archive") from exc


def verify(path: Path) -> dict:
    _check_archive(path)
    ok, verified = verify_backup(path)
    if not ok:
        raise RequestError("invalid_archive")
    return {"created": verified.get("created_at"), "schema": verified.get("schema_version"),
            "files": verified.get("file_count")}


def export(lib: Library, selected: Path) -> dict:
    path = selected.resolve()
    if (selected.is_symlink() or path.suffix.lower() != ".zip" or path.is_relative_to(lib.home.resolve())
            or any((parent / ".git").exists() for parent in path.parents)):
        raise RequestError("unsafe_destination")
    for entry in catalog(lib.home):
        root = resolve(lib.home, entry["key"]).graph.resolve()
        if path.is_relative_to(root):
            raise RequestError("unsafe_destination")
    result = export_backup(lib.paths, path)
    return {"files": result["file_count"], "schema": result["schema_version"]}


def restore(home: Path, selected: Path, name: str, *, graph: Path | None = None,
            sample: bool = False) -> Library:
    name = text(name, 60)
    _check_archive(selected)
    key = uuid.uuid4().hex
    folder = directory(home, key)
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    try:
        ok, _ = restore_backup(selected, folder / "store")
        if not ok:
            raise RequestError("invalid_archive")
        paths = resolve_paths(folder / "store")
        reg = load_registry(paths)
        if len(reg["graphs"]) != 1:
            raise RequestError("single_graph_required")
        entry = reg["graphs"][0]
        gid = entry["graph_id"]
        rules = verified_rules(paths.data_root, gid)
        if rules is None or not read_instance_id(paths):
            raise RequestError("invalid_archive")
        entry.update(path="", name=name, aliases=[], binding_verified=False)
        save_registry(paths, reg)
        external = graph is not None
        if graph is None:
            graph = (folder / "notes").resolve()
            (graph / "pages").mkdir(parents=True)
            if sample:
                from .sample import write_notes
                write_notes(graph)
        else:
            graph = selected_graph(home, graph)
        pin = graph_identity(graph)
        if external or sample:
            ok, _ = relocate_graph(paths, gid, graph)
            if not ok:
                raise RequestError("graph_identity_mismatch")
        else:
            with closing(open_retrieval_store(paths.state_db)) as conn:
                has_files = any((
                    conn.execute("SELECT 1 FROM manual_corrections WHERE page<>? AND isolated=0 LIMIT 1",
                                 (DIALOGUE_SOURCE_PAGE,)).fetchone(),
                    conn.execute("""SELECT 1 FROM knowledge_items k
                                  JOIN knowledge_sources s ON k.knowledge_id=s.knowledge_id
                                  WHERE k.status NOT IN ('isolated','withdrawn','superseded')
                                  AND s.source_page<>? LIMIT 1""", (DIALOGUE_SOURCE_PAGE,)).fetchone(),
                    conn.execute("""SELECT 1 FROM knowledge_items k
                                  JOIN image_evidence e ON k.knowledge_id=e.knowledge_id
                                  WHERE k.status NOT IN ('isolated','withdrawn','superseded') LIMIT 1""").fetchone(),
                    rules.core_pages, rules.progressive_pages, rules.reference_pages,
                ))
            for cp in (paths.data_root / "checkpoints").glob("*.json"):
                task = json.loads(cp.read_text(encoding="utf-8"))
                if task.get("completed_pages") or task.get("pending_pages"):
                    has_files = True
            if has_files:
                raise RequestError("original_graph_required")
            entry.update(path=str(graph.resolve()), binding_verified=True)
            save_registry(paths, reg)
        lib = Library(home, key, name, paths, graph, gid, external, pin)
        lib.command("scan")
        lib.save_metadata()
        return resolve(home, key)
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise
