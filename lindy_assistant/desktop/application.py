"""Desktop commands and the deliberately smaller agent command set."""
from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path

from ..backup import _scan_text_for_secrets
from ..fsutil import file_lock
from ..locator import build_page_index
from ..permissions import publish_rules
from ..scope import ScopeRules, can_catalog, classify_page, compute_rules_hash, rules_to_dict
from . import VERSION, memory
from .projection import browse, related
from .workspace import Library, RequestError, catalog, create, directory, reconnect, resolve, select, text


def _tasks(lib: Library) -> dict:
    tasks = lib.command("task-list").get("tasks", [])
    fields = ("task_id", "status", "revision", "goal", "next_step", "topic", "updated_by", "updated_at")
    return {"tasks": [{k: t[k] for k in fields if k in t} for t in tasks]}


def agent_call(home: Path, key: str, name: str, args: dict, agent: str) -> dict:
    lib = resolve(home, key)
    lib.require_connected()
    if name == "memory_search":
        limit = args.get("limit", 12)
        if type(limit) is not int or not 1 <= limit <= 50:
            raise RequestError("invalid_limit")
        return memory.search(lib, args.get("query", ""), limit=limit)
    if name == "memory_get":
        return memory.detail(lib, args.get("id"))
    if name == "memory_related":
        return related(lib, args.get("id"))
    if name == "memory_evidence":
        return memory.evidence(lib, args.get("id"), args.get("index", 0))
    if name == "memory_propose":
        return memory.save(lib, "propose", args, agent_name=agent)
    if name == "task_resume":
        return _tasks(lib)
    if name == "task_checkpoint":
        tid = text(args.get("task_id"), 64)
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", tid):
            raise RequestError("invalid_task_id")
        goal = text(args.get("goal"), 1400)
        step = text(args.get("next_step", ""), 1400, optional=True)
        if _scan_text_for_secrets(f"{tid}\n{goal}\n{step}"):
            raise RequestError("dialogue_contains_secret_like_content")
        options = []
        if "revision" in args:
            options.append("--expected-rev=" + str(memory.revision(args["revision"])))
        out = lib.command("task-save", f"--agent={agent}", f"--task-id={tid}",
                          f"--goal={goal}", f"--next-step={step}", *options)["checkpoint"]
        return {k: out[k] for k in ("task_id", "status", "revision", "updated_at")}
    raise RequestError("unknown_action")


def _sources(lib: Library) -> dict:
    lib.require_connected()
    rules = lib.rules
    index = build_page_index(lib.graph, rules=rules)
    pages = []
    for name in sorted(index.pages):
        current = classify_page(name, rules)
        if can_catalog(current):
            pages.append({"page": name, "scope": current})
    lib.require_connected()
    if lib.rules != rules:
        raise RequestError("rules_conflict")
    return {"pages": pages, "hash": compute_rules_hash(rules)}


def _exclusions(values: object) -> list[str]:
    if not isinstance(values, list) or len(values) > 256:
        raise RequestError("invalid_exclusions")
    return list(dict.fromkeys(text(v, 256) for v in values))


def _permissions(lib: Library, args: dict) -> dict:
    current = _sources(lib)
    if current["hash"] != args.get("hash"):
        raise RequestError("rules_conflict")
    changes = args.get("changes")
    if not isinstance(changes, list) or not changes or len(changes) > 2048:
        raise RequestError("invalid_changes")
    rules = lib.rules
    pages = {row["page"] for row in current["pages"]}
    columns = {"core": "core_pages", "progressive": "progressive_pages",
               "catalog_only": "catalog_only_pages", "reference": "reference_pages"}
    members = {k: set(v) for k, v in rules_to_dict(rules).items()}
    for entry in changes:
        if not isinstance(entry, dict) or not isinstance(entry.get("scope"), str):
            raise RequestError("invalid_changes")
        name = text(entry.get("page"), 1024)
        if name not in pages or entry["scope"] not in columns:
            raise RequestError("invalid_changes")
        pages.remove(name)
        for column in columns.values():
            members[column].discard(name)
        members[columns[entry["scope"]]].add(name)
    new = ScopeRules.from_dict({k: sorted(values) for k, values in members.items()})
    with file_lock(directory(lib.home, lib.key) / ".scope.lock"):
        try:
            publish_rules(lib.paths, lib.gid, new, expected_hash=current["hash"])
        except ValueError as exc:
            raise RequestError("rules_conflict") from exc
        try:
            result = lib.command("scan")
        except (RequestError, OSError, RuntimeError):
            return {"saved": True, "rescan": True}
    return {"saved": True, "rescan": not result.get("ok", False)}


def _signal(lib: Library) -> dict:
    stamp = directory(lib.home, lib.key) / "agents.json"
    try:
        info = stamp.stat()
        version = f"{info.st_mtime_ns}-{info.st_ino}"
    except FileNotFoundError:
        version = ""
    return {"agentVersion": version, "scope": compute_rules_hash(lib.rules), "connected": lib.connected}


def _snapshot(lib: Library) -> dict:
    libraries = catalog(lib.home)
    available = {row["key"] for row in libraries}
    for key, name in (("demo", "灵感手记"), ("personal", "我的记忆")):
        if key not in available:
            libraries.append({"key": key, "name": name, "external": False})
    return {"workspace": lib.key, "libraries": libraries, "version": VERSION,
            **_signal(lib), **browse(lib)}


def dispatch(home: Path, request: dict, *, selected: Path | None = None,
             graph: Path | None = None) -> dict:
    """Only native file panels can supply selected files. Tools cannot reach this router."""
    action = request.get("action")
    key = request.get("workspace")
    args = request.get("args", {})
    if not isinstance(action, str) or not isinstance(args, dict):
        raise RequestError("invalid_request")
    if action == "start":
        return _snapshot(select(home))
    if action == "libraries":
        return {"libraries": catalog(home)}
    if action == "switch":
        return _snapshot(select(home, text(args.get("key"))))
    if action in {"newLibrary", "connect"}:
        if action == "connect" and selected is None:
            raise RequestError("selection_required")
        exclusions = _exclusions(args.get("exclusions", [])) if action == "connect" else []
        new = create(home, args.get("name"), graph=selected if action == "connect" else None, exclusions=exclusions)
        return _snapshot(select(home, new.key))
    if action in {"verify", "restore"} and selected:
        from .archive import restore, verify
        if action == "verify":
            return verify(selected)
        new = restore(home, selected, args.get("name"), graph=graph, sample=args.get("sample") is True)
        return _snapshot(select(home, new.key))
    lib = resolve(home, key)
    if action == "refresh":
        return _snapshot(lib)
    if action == "signal":
        return _signal(lib)
    if action == "browse":
        page = browse(lib, offset=args.get("offset"), limit=2000)
        if args.get("scope") != page["scope"]:
            raise RequestError("rules_conflict")
        if page["snapshotId"] != args.get("snapshotId"):
            raise RequestError("items_changed")
        return page
    if action == "reconnect" and selected:
        return _snapshot(reconnect(lib, selected))
    if action == "search":
        return memory.search(lib, args.get("query", ""), candidates=True)
    if action == "get":
        return memory.detail(lib, args.get("id"), candidates=True)
    if action == "evidence":
        return memory.evidence(lib, args.get("id"), args.get("index", 0), candidates=True)
    if action in {"create", "edit", "approve", "reject", "correct", "retract"}:
        return memory.save(lib, action, args)
    if action == "sources":
        return _sources(lib)
    if action == "readPage":
        return memory.read_page(lib, args.get("page"))
    if action in {"waiting", "compare", "renew"}:
        from . import review
        lib.require_connected()
        if action == "waiting":
            return review.waiting(lib)
        if action == "compare":
            return review.compare(lib, args.get("id"))
        return review.renew(lib, args)
    if action == "permissions":
        return _permissions(lib, args)
    if action == "scan":
        result = lib.command("scan")
        return {"complete": bool(result.get("ok"))}
    if action == "rename":
        name = text(args.get("name"), 60)
        folder = directory(home, key)
        with file_lock(folder / ".metadata.lock"):
            replace(resolve(home, key), name=name).save_metadata()
        return _snapshot(resolve(home, key))
    if action == "export" and selected:
        from .archive import export
        return export(lib, selected)
    if action == "tasks":
        return _tasks(lib)
    if action in {"agents", "issue", "revoke"}:
        from . import agents
        if action == "agents":
            return agents.list_agents(home, key)
        if action == "issue":
            return agents.issue(home, key, args.get("name"), args.get("scopes"))
        return agents.revoke(home, key, args.get("id"))
    raise RequestError("unknown_action")
