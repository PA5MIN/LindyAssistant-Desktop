"""Graph-scoped views and optimistic memory commands shared by the app and MCP."""
from __future__ import annotations

import hashlib
from contextlib import closing
from typing import Any

from ..backup import _scan_text_for_secrets
from ..knowledge import (
    DIALOGUE_SOURCE_PAGE,
    EvidenceSource,
    check_knowledge_visibility,
    is_dialogue_source,
    recall_active_knowledge_with_budget,
    record_manual_correction,
)
from ..scope import can_distill, can_read_body, classify_page, restricted_name
from ..store import open_store
from .workspace import Library, RequestError, identifier, text

MAX_ITEMS = 3000
MAX_EVIDENCE = 36_000
KINDS = {"experience", "user_principle", "case", "historical_view", "external_reference"}


def revision(value: object) -> int:
    if type(value) is not int or not 1 <= value < 2**53:
        raise RequestError("invalid_revision")
    return value


def _list(value: object) -> list[str]:
    if not isinstance(value, list) or len(value) > 24:
        raise RequestError("invalid_list")
    return [text(v, 640) for v in value]


def _list_options(name: str, values: list[str]) -> list[str]:
    # Prefix each value so argparse cannot interpret user text as another option.
    return ["--" + name, *[" " + v if v.startswith("-") else v for v in values]]


def _card(item: dict) -> dict:
    return {
        "id": item["knowledge_id"], "title": item["title"], "topic": item["topic"],
        "kind": item["kind"], "status": "candidate" if item.get("legacy_unapproved_ai") else item["status"],
        "revision": item["revision"], "author": item["created_by"], "editor": item["updated_by"],
        "created": item["created_at"], "updated": item["updated_at"] or item["created_at"],
        "source": "" if is_dialogue_source(item["source_page"]) else item["source_page"],
        "also": list(dict.fromkeys(s["source_page"] for s in item.get("evidence", [])
                                    if not is_dialogue_source(s["source_page"]))),
        "preview": item["content"][:98], "layer": item.get("layer", ""),
        "conditionsCount": len(item["conditions"]), "exceptionsCount": len(item["exceptions"]),
    }


def _recall(lib: Library, conn, *, candidates=False, query="", target="", limit=MAX_ITEMS) -> tuple[list, dict]:
    return recall_active_knowledge_with_budget(
        conn, lib.gid, effective_rules=lib.rules, include_candidates=candidates,
        query=query or None, target_ids=[target] if target else None, limit=limit,
        max_chars=64_000_000,
    )


def search(lib: Library, query: str = "", *, candidates=False, limit=MAX_ITEMS) -> dict:
    query = text(query, 512, optional=True)
    if type(limit) is not int or not 1 <= limit <= MAX_ITEMS:
        raise RequestError("invalid_limit")
    if not query:
        from .projection import browse
        page = browse(lib, candidates=candidates, limit=limit)
        return {"items": page["items"], "more": page["more"]}
    with lib.reader() as conn:
        rows, budget = _recall(lib, conn, candidates=candidates, query=query, limit=limit)
    cards = [_card(item) for item in rows]
    return {"items": cards, "more": bool(budget.get("omitted_due_to_limit") or
                                         budget.get("omitted_due_to_budget") or budget.get("pool_capped"))}


def _get(lib: Library, kid: str, *, candidates=False) -> dict:
    kid = identifier(kid)
    with lib.reader() as conn:
        items, _ = _recall(lib, conn, candidates=candidates, target=kid, limit=1)
        if not items or items[0]["knowledge_id"] != kid:
            raise RequestError("knowledge_not_accessible")
        item = items[0]
        allowed, _, _ = check_knowledge_visibility(conn, lib.gid, kid, effective_rules=lib.rules)
        if not allowed or (not candidates and _card(item)["status"] != "active"):
            raise RequestError("knowledge_not_accessible")
        rows = conn.execute(
            "SELECT source_page, role, source_block_id, source_fingerprint FROM knowledge_sources "
            "WHERE graph_id=? AND knowledge_id=? ORDER BY role!='primary', role, source_page, source_block_id",
            (lib.gid, kid),
        )
        item["sources"] = [dict(page=p, role=r, block=b, fp=f) for p, r, b, f in rows if not is_dialogue_source(p)]
        item["has_images"] = bool(conn.execute(
            "SELECT 1 FROM image_evidence WHERE graph_id=? AND knowledge_id=? LIMIT 1", (lib.gid, kid)
        ).fetchone())
        if item.get("supersedes_id") and candidates:
            prev = item["supersedes_id"]
            permitted, _, _ = check_knowledge_visibility(
                conn, lib.gid, prev, effective_rules=lib.rules, allow_superseded=True
            )
            if permitted:
                result = conn.execute(
                    "SELECT title,content,created_at FROM knowledge_items "
                    "WHERE knowledge_id=? AND graph_id=? AND status='superseded'", (prev, lib.gid)
                ).fetchone()
                if result:
                    item["previous"] = {"title": result[0], "content": result[1], "created": result[2]}
        return item


def detail(lib: Library, kid: str, *, candidates=False) -> dict:
    item = _get(lib, kid, candidates=candidates)
    return {
        **_card(item), "content": item["content"], "conditions": item["conditions"],
        "exceptions": item["exceptions"], "basis": item["evidence_scope"],
        "sources": [{key: s[key] for key in ("page", "role", "block")} for s in item["sources"]],
        "hasImages": item["has_images"], "previous": item.get("previous"),
        "canCorrect": not item["has_images"] and not item["source_block_id"] and
                      all(s["role"] in {"primary", "supporting", "case", "condition", "exception"}
                          for s in item["sources"]),
    }


def read_page(lib: Library, page: str, *, bound=MAX_EVIDENCE) -> dict:
    page = text(page, 1024)
    if is_dialogue_source(page) or not can_read_body(classify_page(page, lib.rules)):
        raise RequestError("source_unavailable")
    data = lib.command("read", f"--page={page}", "--no-expand", "--reader=markdown", "--read-only")
    rules = lib.rules
    if data.get("page") != page or not can_read_body(classify_page(page, rules)):
        raise RequestError("source_unavailable")
    body = data["expanded"]
    restricted = [restricted_name(part) for part in (*rules.exclude_pages, *rules.exclude_prefixes)]
    if restricted:
        def safe_line(line: str) -> str:
            normalized = restricted_name(line)
            return "〔受限引用已隐藏〕" if any(part in normalized for part in restricted) else line
        body = "\n".join(safe_line(line) for line in body.split("\n"))
    return {"page": page, "body": body[:bound], "truncated": len(body) > bound,
            "fingerprint": data["primary_fingerprint"]}


def evidence(lib: Library, kid: str, index: int = 0, *, candidates=False) -> dict:
    item = _get(lib, kid, candidates=candidates)
    if type(index) is not int or not 0 <= index < len(item["sources"]):
        raise RequestError("source_unavailable")
    src = item["sources"][index]
    result = read_page(lib, src["page"], bound=MAX_EVIDENCE if candidates else 12000)
    primary = item["evidence_scope"] in {"primary_only", "independent_primary_partial_page"}
    expected = src["fp"]
    if not primary and expected and expected != result["fingerprint"]:
        with lib.reader() as conn:
            match = conn.execute(
                "SELECT primary_fingerprint FROM catalog_state WHERE graph_id=? AND page=? AND fingerprint=?",
                (lib.gid, src["page"], expected),
            ).fetchone()
            if match and match[0]:
                expected = match[0]
    result["changed"] = (expected != result["fingerprint"]) if expected else None
    result["block"] = src["block"]
    result["role"] = src["role"]
    return result


def _source_options(lib: Library, data: dict, old: dict | None, action: str, agent: bool) -> list[str]:
    page = old["source_page"] if old else data.get("source", "")
    if not isinstance(page, str) or (not old and is_dialogue_source(page)):
        raise RequestError("invalid_text")
    if not page or is_dialogue_source(page):
        if agent:
            basis = "ai_inference"
        elif action == "approve":
            basis = "user_approved"
        else:
            scope = old["evidence_scope"] if old else ""
            basis = scope[9:] if scope.startswith("dialogue_") else "user_statement"
        return ["--dialogue-source", f"--dialogue-basis={basis}"]
    page = text(page, 1024)
    if not can_distill(classify_page(page, lib.rules)):
        raise RequestError("source_unavailable")
    if old:
        options = [f"--source-page={page}", "--source-fp=" + old["source_fingerprint"],
                   "--source-block-id=" + old["source_block_id"]]
        if old["evidence_scope"] in {"primary_only", "independent_primary_partial_page"}:
            options.append("--primary-only")
        return options
    current = read_page(lib, page)
    if current["fingerprint"] != data.get("fingerprint"):
        raise RequestError("source_changed")
    return [f"--source-page={page}", "--source-fp=" + current["fingerprint"], "--primary-only"]


def _correct(lib: Library, old: dict, title: str, topic: str, content: str,
             conditions: list[str], exceptions: list[str]) -> str:
    if old["has_images"] or old["source_block_id"]:
        raise RequestError("complex_evidence")
    extra = []
    for src in old["sources"]:
        if src["role"] == "primary":
            continue
        if src["role"] not in {"supporting", "case", "condition", "exception"}:
            raise RequestError("complex_evidence")
        extra.append(EvidenceSource(src["page"], src["fp"], src["block"], src["role"], lib.gid))
    args: dict[str, Any]
    if old["kind"] == "manual_correction":
        args = {"revise_id": old["knowledge_id"], "expected_rev": old["revision"]}
    else:
        args = {"supersedes_id": old["knowledge_id"], "expected_target_rev": old["revision"], "evidence": extra}
    fp = old["source_fingerprint"]
    if old["source_page"] == DIALOGUE_SOURCE_PAGE:
        fp = "dlg:" + hashlib.sha256(f"{title}\n{content}".encode()).hexdigest()[:16]
    try:
        with closing(open_store(lib.paths.state_db)) as conn:
            return record_manual_correction(
                conn, lib.paths.knowledge_dir, lib.gid, topic, title, content, old["source_page"], fp,
                agent="我", effective_rules=lib.rules, conditions=conditions, exceptions=exceptions, **args,
            )
    except ValueError as exc:
        raise RequestError(str(exc).split(":")[0]) from exc


def save(lib: Library, action: str, data: dict, *, agent_name: str | None = None) -> dict:
    lib.require_connected()
    if action not in {"create", "edit", "approve", "reject", "retract", "correct", "propose"}:
        raise RequestError("unknown_action")
    agent = action == "propose"
    if agent != bool(agent_name) or (agent and any(k in data for k in ("source", "id", "revision", "kind"))):
        raise RequestError("unknown_action")
    old = None
    if action not in {"create", "propose"}:
        old = _get(lib, data.get("id"), candidates=True)
        if revision(data.get("revision")) != old["revision"]:
            raise RequestError("revision_conflict")
        pending = _card(old)["status"] == "candidate"
        if action in {"approve", "reject"} and not pending:
            raise RequestError("not_candidate")
        if action in {"correct", "retract"} and pending:
            raise RequestError("candidate_only")
        if action in {"reject", "retract"}:
            lib.command("retract", "--id=" + old["knowledge_id"], f"--expected-rev={old['revision']}",
                        "--agent=我", "--reason=" + ("未采纳" if pending else "用户撤回"))
            return {"id": old["knowledge_id"], "withdrawn": True}
    values = dict(old or {}, **data)
    title = text(values.get("title"), 180)
    topic = text(values.get("topic"), 80)
    content = text(values.get("content"), 32000)
    conditions = _list(values.get("conditions", []))
    exceptions = _list(values.get("exceptions", []))
    if _scan_text_for_secrets("\n".join([title, topic, content, *conditions, *exceptions])):
        raise RequestError("dialogue_contains_secret_like_content")
    if old and (action == "correct" or old["kind"] == "manual_correction"):
        kid = _correct(lib, old, title, topic, content, conditions, exceptions)
        return {"id": kid}
    if agent:
        kind = "candidate"
    elif old and action == "edit":
        kind = "candidate" if _card(old)["status"] == "candidate" else old["kind"]
    else:
        kind = text(data.get("kind", "experience"))
        if kind not in KINDS:
            raise RequestError("invalid_kind")
    options = _source_options(lib, data, old, action, agent)
    if old:
        options.extend(["--revise-id=" + old["knowledge_id"], f"--expected-rev={old['revision']}"])
    if not agent and kind != "candidate":
        options.append("--user-approved")
    result = lib.command("ingest", "--agent=" + (agent_name if agent else "我"), f"--topic={topic}",
                         f"--title={title}", f"--kind={kind}", f"--content={content}", *options,
                         *_list_options("conditions", conditions), *_list_options("exceptions", exceptions))
    return {"id": identifier(result["result"]), "status": "candidate" if kind == "candidate" else "active"}
