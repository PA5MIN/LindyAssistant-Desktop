"""Synthetic read-only dashboard pagination and privacy tests."""
from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
import uuid
from contextlib import contextmanager, redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lindy_assistant import __main__ as cli
from lindy_assistant.desktop import application
from lindy_assistant.desktop.memory import _card
from lindy_assistant.desktop.projection import browse
from lindy_assistant.desktop.workspace import Library, RequestError, create
from lindy_assistant.knowledge import DIALOGUE_SOURCE_PAGE, recall_active_knowledge_with_budget
from lindy_assistant.scope import RulesUnavailableError, ScopeRules, compute_rules_hash, save_persisted_rules
from lindy_assistant.store import open_store


class ProjectionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.lib = create(Path(tmp.name) / "workspaces", "Synthetic")
        self.db = open_store(self.lib.paths.state_db)
        self.addCleanup(self.db.close)
        self.gid = self.lib.gid

    def seed(self, count=1, *, status="active", kind="experience", topic="Index",
             source=DIALOGUE_SOURCE_PAGE, notes=(), gid=None):
        ids = [str(uuid.uuid4()) for _ in range(count)]
        gid = gid or self.gid
        self.db.executemany(
            """INSERT INTO knowledge_items
               (knowledge_id, graph_id, topic, title, content, kind, status, conditions_json, exceptions_json,
                created_at, updated_at, created_by, updated_by, revision, unverified_notes_json)
               VALUES (?, ?, ?, ?, ?, ?, ?, '["one","two"]', '["exception"]',
                       '2026-01-01', '2026-02-01', 'Writer', 'Editor', 3, ?)""",
            [(kid, gid, topic, f"Memory {i}", "记" * 98 + "NO_FULL_BODY", kind, status, json.dumps(notes))
             for i, kid in enumerate(ids)],
        )
        self.db.executemany(
            """INSERT INTO knowledge_sources
               (knowledge_id, graph_id, source_page, source_fingerprint, role)
               VALUES (?, ?, ?, 'fp', 'primary')""",
            [(kid, gid, source) for kid in ids],
        )
        self.db.commit()
        return ids

    def pages(self):
        save_persisted_rules(self.lib.paths.data_root, self.gid, ScopeRules(core_pages=["A", "B", "C"]))
        self.db.executemany(
            """INSERT INTO catalog_state (graph_id, page, scope_state, status, fingerprint, primary_fingerprint)
               VALUES (?, ?, 'core', 'fresh', 'fp', 'fp')""",
            [(self.gid, page) for page in "ABC"],
        )
        self.db.commit()

    def test_all_memories_and_pending_survive_large_equal_time_pages(self):
        formal = self.seed(3021)
        pending, = self.seed(kind="candidate", status="candidate", topic="Proposal")
        self.db.execute("UPDATE knowledge_items SET updated_at='2026-03-01' WHERE knowledge_id=?", (formal[1],))
        self.db.commit()
        version = self.db.execute("PRAGMA data_version").fetchone()
        first = browse(self.lib, limit=3000)
        self.assertEqual((first["total"], first["pending"]), (3022, 1))
        self.assertEqual(first["topics"], [{"name": "Index", "count": 3021}])
        self.assertEqual(first["nextOffset"], 3000)
        self.assertTrue(first["more"])
        last = browse(self.lib, offset=first["nextOffset"])
        self.assertEqual((last["total"], last["pending"], last["nextOffset"]), (3022, 1, 3022))
        self.assertFalse(last["more"])
        self.assertEqual(len(last["items"]), 22)
        ids = [card["id"] for card in first["items"] + last["items"]]
        self.assertEqual(ids, [formal[1], pending, *reversed(formal[2:]), formal[0]])
        self.assertEqual(self.db.execute("PRAGMA data_version").fetchone(), version)

        self.db.execute("UPDATE knowledge_items SET updated_at='2025-12-31' WHERE knowledge_id=?", (pending,))
        self.db.commit()
        new_page = browse(self.lib)
        self.assertEqual((len(new_page["items"]), new_page["pending"]), (1000, 1))
        self.assertEqual(browse(self.lib, offset=3021)["items"][0]["id"], pending)
        agent_page = browse(self.lib, candidates=False, offset=3021)
        self.assertEqual((agent_page["total"], agent_page["pending"]), (3021, 0))
        self.assertEqual(agent_page["items"], [])
        self.assertFalse(agent_page["more"])
        self.assertNotIn("Proposal", json.dumps(agent_page))

    def test_counts_and_offset_ignore_revoked_incomplete_and_other_graph_rows(self):
        self.pages()
        old, = self.seed(source="A", topic="Public")
        hidden, = self.seed(source="B", topic="Restricted")
        linked, = self.seed(source="A", topic="Dependent")
        newest, = self.seed(source="A", topic="Public")
        self.seed(kind="candidate", status="candidate", source="B", topic="Proposal")
        self.seed(gid=uuid.uuid4().hex, topic="Elsewhere")
        self.seed(source="C", topic="Failed")
        for status in ("isolated", "withdrawn", "superseded", "stale"):
            self.seed(status=status, topic="Inactive")
        self.db.execute(
            """INSERT INTO knowledge_sources (graph_id, knowledge_id, source_page, role)
               VALUES (?, ?, 'B', 'referenced')""", (self.gid, linked),
        )
        self.db.execute("UPDATE catalog_state SET status='read_failed' WHERE page='C'")
        self.db.commit()
        self.assertEqual(browse(self.lib)["total"], 5)
        save_persisted_rules(
            self.lib.paths.data_root, self.gid, ScopeRules(core_pages=["A", "C"], reference_pages=["B"]),
        )
        page = browse(self.lib, limit=1)
        self.assertEqual((page["total"], page["pending"]), (2, 0))
        self.assertEqual(page["topics"], [{"name": "Public", "count": 2}])
        self.assertEqual(page["items"][0]["id"], newest)
        self.assertEqual(browse(self.lib, offset=page["nextOffset"])["items"][0]["id"], old)
        self.assertNotIn(hidden, json.dumps(page))
        invalid = self.lib.paths.data_root / "rules" / f"{self.gid}.json"
        invalid.write_text("{", encoding="utf-8")
        with self.assertRaises(RulesUnavailableError):
            browse(self.lib)

    def test_agent_relations_follow_older_sources_and_filter_before_limit(self):
        self.pages()
        linked, = self.seed(source="A", topic="Older")
        self.seed(3001, topic="Unrelated")
        recent = self.seed(14, topic="Focus")
        self.seed(source="A", status="candidate", kind="candidate")
        self.seed(source="A", kind="ai_inference")
        self.seed(source="A", status="withdrawn")
        self.seed(source="A", gid=uuid.uuid4().hex)
        focus, = self.seed(source="A", topic="Focus")
        result = application.agent_call(self.lib.home, self.lib.key, "memory_related", {"id": focus}, "Reader")
        self.assertEqual([item["id"] for item in result["items"]], [linked, *list(reversed(recent))[:11]])
        self.assertEqual(result["items"][0]["relation"], "source")
        self.assertEqual(result["items"][1]["relation"], "topic")
        save_persisted_rules(self.lib.paths.data_root, self.gid, ScopeRules(exclude_pages=["A"]))
        with self.assertRaisesRegex(RequestError, "knowledge_not_accessible"):
            application.agent_call(self.lib.home, self.lib.key, "memory_related", {"id": focus}, "Reader")

    def test_snapshot_policy_stamp_matches_the_scope_used_for_cards(self):
        self.pages()
        self.seed(source="A")
        original = application._signal

        def policy_switch(lib):
            data = original(lib)
            save_persisted_rules(lib.paths.data_root, lib.gid, ScopeRules(exclude_pages=["A"]))
            return data

        with patch.object(application, "_signal", policy_switch):
            snapshot = application.dispatch(self.lib.home, {"action": "refresh", "workspace": self.lib.key})
        self.assertEqual(snapshot["items"], [])
        self.assertEqual(snapshot["scope"], compute_rules_hash(self.lib.rules))

    def test_card_shape_and_legacy_approval_match_recall(self):
        self.pages()
        approved, = self.seed(source="A", kind="ai_inference", notes=["approval:user_approved", "layer:map"])
        legacy, = self.seed(kind="ai_inference", notes=["not approval:user_approved"])
        correction, = self.seed(kind="manual_correction", topic="Corrections")
        self.db.execute("UPDATE knowledge_items SET updated_at='' WHERE knowledge_id=?", (approved,))
        self.db.executemany(
            """INSERT INTO knowledge_sources (graph_id, knowledge_id, source_page, role, source_block_id)
               VALUES (?, ?, ?, ?, ?)""",
            [(self.gid, approved, "B", "supporting", "first"),
             (self.gid, approved, "B", "supporting", "second"),
             (self.gid, approved, "C", "case", "third")],
        )
        self.db.commit()
        rows, _ = recall_active_knowledge_with_budget(
            self.db, self.gid, include_candidates=True, effective_rules=self.lib.rules,
        )
        expected = {item["knowledge_id"]: _card(item) for item in rows}
        result = browse(self.lib)
        actual = {item["id"]: item for item in result["items"]}
        self.assertEqual(actual, expected)
        self.assertEqual(actual[approved]["also"], ["C", "B"])
        self.assertEqual(actual[approved]["updated"], actual[approved]["created"])
        self.assertEqual(actual[approved]["layer"], "map")
        self.assertEqual(actual[legacy]["status"], "candidate")
        only_formal = browse(self.lib, candidates=False)
        self.assertEqual([c["id"] for c in only_formal["items"]], [correction, approved])
        self.assertEqual((only_formal["pending"], only_formal["total"]), (0, 2))
        self.assertEqual(sum(t["count"] for t in result["topics"]), 2)

    def test_only_requested_visible_previews_cross_the_sqlite_boundary(self):
        self.pages()
        self.seed(8)
        hidden, = self.seed(source="B")
        save_persisted_rules(self.lib.paths.data_root, self.gid, ScopeRules(core_pages=["A"]))
        reader = self.lib.reader
        previews = []

        def decode(data):
            value = data.decode()
            self.assertNotIn("NO_FULL_BODY", value)
            if value.startswith("记"):
                previews.append(value)
            return value

        @contextmanager
        def guarded_reader(lib):
            with reader() as conn:
                conn.text_factory = decode
                yield conn

        with patch.object(Library, "reader", guarded_reader):
            page = browse(self.lib, offset=3, limit=2)
        self.assertEqual(page["total"], 8)
        self.assertNotIn(hidden, json.dumps(page))
        self.assertEqual(previews, ["记" * 98] * 2)
        self.assertEqual([card["preview"] for card in page["items"]], previews)

    def test_invalid_page_arguments_rejected(self):
        for args in ({"limit": 0}, {"limit": 3001}, {"limit": True}, {"offset": -1},
                     {"offset": False}, {"offset": 0.5}, {"candidates": "true"}):
            with self.subTest(args=args), self.assertRaises(RequestError):
                browse(self.lib, **args)

    def test_rebuild_reports_only_public_sync_fields(self):
        status = {"semantic_status": "ready", "active_model": "bge-m3"}
        internal = {"ok": True, "encoded_items": 2, "removed_items": 3, "future_private_field": "sensitive"}
        output = io.StringIO()
        with patch.object(cli, "get_semantic_status", return_value=status), \
             patch.object(cli, "verify_installed_model", return_value=(True, "", {})), \
             patch.object(cli, "sync_semantic_index", return_value=internal), redirect_stdout(output):
            rc = cli.main(["semantic-rebuild", "--data-root", str(self.lib.paths.data_root), "--json"])
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(output.getvalue()), {"ok": True, "encoded_items": 2})


if __name__ == "__main__":
    unittest.main()
