"""Desktop-only comparison and explicit renewal of stale, authorized memories."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass

from ..backup import _scan_text_for_secrets
from ..knowledge import EVIDENCE_ROLES, check_knowledge_visibility, is_dialogue_source
from ..knowledge_status import stale_partition
from ..md_parse import parse_document
from ..scope import ScopeRules, classify_page, compute_rules_hash
from . import memory
from .workspace import Library, RequestError, identifier, text


def _visible(lib: Library, conn: sqlite3.Connection, kid: str, rules: ScopeRules) -> dict | None:
    allowed, _, item = check_knowledge_visibility(
        conn, lib.gid, kid, knowledge_dir=lib.paths.knowledge_dir, effective_rules=rules,
        allow_stale_status=True, require_fresh_sources=False,
    )
    return item if allowed else None


def waiting(lib: Library) -> dict:
    lib.require_connected()
    rules = lib.rules
    items = []
    with lib.reader() as conn:
        rows = conn.execute(
            """SELECT knowledge_id FROM knowledge_items WHERE graph_id=? AND status='stale'
               ORDER BY COALESCE(NULLIF(updated_at, ''), created_at) DESC, rowid DESC""",
            (lib.gid,),
        )
        for (kid,) in rows:
            item = _visible(lib, conn, kid, rules)
            if not item:
                continue
            topic, rev, page = conn.execute(
                """SELECT k.topic, k.revision, COALESCE(s.source_page, '')
                   FROM knowledge_items k LEFT JOIN knowledge_sources s
                     ON k.knowledge_id=s.knowledge_id AND k.graph_id=s.graph_id AND s.role='primary'
                   WHERE k.graph_id=? AND k.knowledge_id=?""",
                (lib.gid, kid),
            ).fetchone()
            items.append({"id": kid, "title": item["title"], "topic": topic, "revision": rev,
                          "source": "" if is_dialogue_source(page) else page})
    lib.require_connected()
    if lib.rules != rules:
        raise RequestError("rules_conflict")
    return {"items": items}


@dataclass(frozen=True)
class _Source:
    page: str
    role: str
    block: str
    saved: str
    primary: str | None
    expanded: str | None
    status: str | None
    complete: str | None
    dependencies: bool

    def preview(self, lib: Library, rules: ScopeRules) -> tuple[dict, str]:
        result = {"page": self.page, "role": self.role, "body": "", "truncated": False, "changed": None}
        if is_dialogue_source(self.page):
            result["page"] = ""
            return result, "complex_evidence"
        if self.status in (None, "read_failed", "restricted", "catalog_only") or self.page != self.page.strip():
            return result, "source_unavailable"
        try:
            current = memory.read_page(lib, self.page)
        except RequestError:
            return result, "source_unavailable"

        body, live = current["body"], current["fingerprint"]
        refs = parse_document(body).refs
        if any(classify_page(ref.raw_target, rules) == "exclude" for ref in refs):
            return result, "complex_evidence"
        result.update(body=body, truncated=current["truncated"])
        if self.saved and self.primary == self.expanded:
            result["changed"] = self.saved != live
        if current["truncated"]:
            return result, "source_too_large"
        if self.primary != live or self.status == "stale":
            return result, "source_changed"
        if (not self.saved or self.block or self.dependencies or self.complete != "complete"
                or self.primary != self.expanded or self.role not in {"primary", *EVIDENCE_ROLES}
                or any(ref.is_embed or ref.ref_kind in {"image", "block_ref"} for ref in refs)):
            return result, "complex_evidence"
        return result, ""


def _sources(conn: sqlite3.Connection, gid: str, kid: str) -> list[_Source]:
    return [_Source(*row) for row in conn.execute(
        """SELECT s.source_page, s.role, s.source_block_id, s.source_fingerprint,
                  c.primary_fingerprint, c.fingerprint, c.status, c.completeness,
                  EXISTS (SELECT 1 FROM dependencies d WHERE d.graph_id=s.graph_id AND d.src_page=s.source_page)
                  OR EXISTS (SELECT 1 FROM unresolved_refs u
                             WHERE u.graph_id=s.graph_id AND u.src_page=s.source_page)
           FROM knowledge_sources s LEFT JOIN catalog_state c
             ON c.graph_id=s.graph_id AND c.page=s.source_page
           WHERE s.graph_id=? AND s.knowledge_id=?
           ORDER BY s.role!='primary', s.role, s.source_page, s.source_block_id""",
        (gid, kid),
    )]


@dataclass(frozen=True)
class _Review:
    view: dict
    sources: list[_Source]
    scope: str


def _review(lib: Library, kid: str, expected: int | None = None) -> _Review:
    lib.require_connected()
    rules = lib.rules
    with lib.reader() as conn:
        item = _visible(lib, conn, kid, rules)
        if not item:
            raise RequestError("knowledge_not_accessible")
        topic, rev, scope, notes, images = conn.execute(
            """SELECT topic, revision, evidence_scope, unverified_notes_json,
                      EXISTS (SELECT 1 FROM image_evidence WHERE graph_id=? AND knowledge_id=?)
               FROM knowledge_items WHERE graph_id=? AND knowledge_id=?""",
            (lib.gid, kid, lib.gid, kid),
        ).fetchone()
        if expected is not None and expected != rev:
            raise RequestError("revision_conflict")
        if item["status"] != "stale":
            raise RequestError("knowledge_not_accessible")
        sources = _sources(conn, lib.gid, kid)
        partition = stale_partition(conn, kid, item["kind"], notes)

    kind = item["kind"]
    reason = ""
    if (images or sum(s.role == "primary" for s in sources) != 1
            or scope not in {"full", "primary_only", "independent_primary_partial_page"}
            or (scope == "independent_primary_partial_page" and kind != "candidate")
            or kind not in memory.KINDS | {"candidate", "ai_inference"}
            or (kind == "user_principle" and partition == "candidate")):
        reason = "complex_evidence"
    previews = []
    for source in sources:
        preview, issue = source.preview(lib, rules)
        previews.append(preview)
        reason = reason or issue
    lib.require_connected()
    if lib.rules != rules:
        raise RequestError("rules_conflict")

    view = {
        "id": kid, "title": item["title"], "topic": topic, "content": item["content"],
        "kind": kind, "revision": rev, "conditions": json.loads(item["conditions_json"]),
        "exceptions": json.loads(item["exceptions_json"]), "sources": previews,
        "canRenew": not reason, "reason": reason, "partition": partition,
    }
    # Bind the confirmation to exactly the text, graph, policy and evidence the user saw.
    if reason:
        view["stamp"] = ""
    else:
        fingerprints = [(s.saved, s.primary) for s in sources]
        snapshot = [lib.key, lib.pin, lib.gid, compute_rules_hash(rules), scope, fingerprints, view]
        view["stamp"] = hashlib.sha256(json.dumps(snapshot, ensure_ascii=False).encode()).hexdigest()
    return _Review(view, sources, scope)


def compare(lib: Library, kid: str) -> dict:
    return _review(lib, identifier(kid)).view


def renew(lib: Library, args: dict) -> dict:
    if not isinstance(args, dict) or set(args) != {"id", "revision", "stamp", "content"}:
        raise RequestError("invalid_request")
    kid, rev = identifier(args["id"]), memory.revision(args["revision"])
    content = text(args["content"], 32_000)
    current = _review(lib, kid, rev)
    view = current.view
    if not view["canRenew"]:
        raise RequestError(view["reason"])
    if args["stamp"] != view["stamp"]:
        raise RequestError("source_changed")
    if _scan_text_for_secrets("\n".join([view["title"], view["topic"], content,
                                         *view["conditions"], *view["exceptions"]])):
        raise RequestError("dialogue_contains_secret_like_content")

    primary, *others = current.sources
    options = []
    if current.scope != "full":
        options.append("--primary-only")
    if current.scope == "independent_primary_partial_page":
        options.append("--independent-primary-evidence")
    if view["kind"] in {"user_principle", "ai_inference"} and view["partition"] == "active":
        options.append("--user-approved")
    if others:
        evidence = [{"page": s.page, "role": s.role, "fp": s.primary} for s in others]
        options.append("--evidence-json=" + json.dumps(evidence, ensure_ascii=False))
    try:
        response = lib.command(
            "ingest", "--agent=我", "--revise-id=" + kid, f"--expected-rev={rev}",
            "--title=" + view["title"], "--topic=" + view["topic"], "--kind=" + view["kind"],
            "--content=" + content, "--source-page=" + primary.page, f"--source-fp={primary.primary}", *options,
        )
    except RequestError as exc:
        # A second scan or edit can land between comparison and the CLI's own freshness checks.
        if str(exc) in {"source_changed_on_disk_rescan_required", "primary_only_requires_unexpanded_primary_fp",
                        "source_fingerprint_mismatch", "source_status_invalid", "evidence_invalid"}:
            raise RequestError("source_changed") from exc
        if str(exc) in {"source_missing_or_moved_rescan_required", "source_ambiguous_rescan_required",
                        "source_read_failed_rescan_required"}:
            raise RequestError("source_unavailable") from exc
        if str(exc).endswith("_revoked_by_rules"):
            raise RequestError("knowledge_not_accessible") from exc
        raise
    if response["result"] != kid:
        raise RequestError("workspace_changed")
    return {"id": kid, "status": view["partition"]}
