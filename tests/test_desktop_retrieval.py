"""Local, synthetic tests for permissions, partitions and complete card envelopes."""
from __future__ import annotations

import io
import json
import sqlite3
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lindy_assistant import __main__ as cli, knowledge, semantic
from lindy_assistant.graphs import register_graph
from lindy_assistant.knowledge import (
    KnowledgeItem,
    ingest_l2_item,
    recall_active_knowledge_with_budget,
    render_l2_markdown,
)
from lindy_assistant.paths import resolve_paths
from lindy_assistant.resume import build_dynamic_resume
from lindy_assistant.scope import RulesUnavailableError, ScopeRules, save_persisted_rules
from lindy_assistant.search_index import ensure_fts_synced
from lindy_assistant.store import RetrievalStoreError, open_retrieval_store, open_store


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.paths = resolve_paths(data_root_override=self.root / "data")
        self.paths.data_root.mkdir()
        graph = self.root / "graph"
        (graph / "pages").mkdir(parents=True)
        (graph / "journals").mkdir()
        self.gid = register_graph(self.paths, graph, set_default=True)["graph_id"]
        self.rules = ScopeRules(core_pages=["A", "B"])
        self.only_a = ScopeRules(core_pages=["A"], reference_pages=["B"])
        save_persisted_rules(self.paths.data_root, self.gid, self.rules)
        self.conn = open_store(self.paths.state_db)
        self.addCleanup(self.conn.close)
        self.conn.executemany(
            """INSERT INTO catalog_state(graph_id,page,scope_state,status,fingerprint,primary_fingerprint)
               VALUES (?,?,'core','active','fp','fp')""",
            [(self.gid, page) for page in self.rules.core_pages],
        )
        self.conn.commit()
        self.sent = []

    def add(self, title, page="A", kind="experience", topic="Shared"):
        ai = kind == "ai_inference"
        ok, kid = ingest_l2_item(
            self.conn, self.paths.knowledge_dir,
            KnowledgeItem(
                topic=topic, title=title, content="body " + title, kind=kind,
                source_graph_id=self.gid, source_page=page, source_fingerprint="fp",
                status="candidate" if kind == "candidate" else "active",
            ),
            user_approved=ai, effective_rules=self.rules,
        )
        self.assertTrue(ok, kid)
        return kid

    def run_cli(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = cli.main([*args, "--data-root", str(self.paths.data_root), "--json"])
        raw = out.getvalue().strip()
        self.assertEqual(code, 0, raw)
        return raw, json.loads(raw)

    def embed(self, batch):
        self.sent.extend(batch)
        return [[1.0, 0.0] for _ in batch]

    def sync(self, **kwargs):
        return semantic.sync_semantic_index(
            self.conn, self.paths, self.gid, model_id="synthetic", dim=2,
            embed_passages_fn=self.embed, **kwargs,
        )

    def test_sync_limits_text_fetch_and_encoder_and_purges_permanent_revocations(self):
        self.add("first")
        other = self.add("second", "B")
        self.assertEqual(self.sync()["encoded_items"], 2)
        self.sent.clear()
        self.conn.execute("UPDATE knowledge_items SET content='revised' WHERE knowledge_id=?", (other,))
        self.conn.commit()
        queries = []
        self.conn.set_trace_callback(queries.append)
        temporary = self.sync(effective_rules=self.only_a)
        self.conn.set_trace_callback(None)
        self.assertEqual(self.sent, [])
        self.assertEqual(temporary["removed_items"], 0)
        for query in queries:
            if "content" in query and "knowledge_items" in query:
                self.assertIn("knowledge_id IN", query)
                self.assertNotIn(other, query)
        self.assertEqual(self.sync()["encoded_items"], 1)
        self.sent.clear()
        save_persisted_rules(self.paths.data_root, self.gid, self.only_a)
        self.assertEqual(semantic.get_semantic_status(self.paths, self.gid)["vector_chunk_count"], 1)
        synced = self.sync(effective_rules=self.rules)
        self.assertEqual(synced["removed_items"], 1)
        self.assertEqual(synced["total_chunks"], 1)
        self.assertEqual(self.sent, [])
        self.assertEqual(self.sync(full_rebuild=True)["encoded_items"], 1)
        self.assertFalse(any("second" in t or "revised" in t for t in self.sent))

    def test_lost_rules_prevent_rebuild(self):
        self.add("first")
        path = self.paths.data_root / "rules" / (self.gid + ".json")
        path.write_text("{", encoding="utf-8")
        with self.assertRaises(RulesUnavailableError):
            self.sync(full_rebuild=True)
        self.assertEqual(self.sent, [])

    def test_recall_semantic_respects_temporary_scope_and_query_partition(self):
        self.add("first")
        self.add("second", "B")
        self.add("draft", kind="candidate")
        temp_rules = self.root / "narrow.json"
        temp_rules.write_text(json.dumps({"reference_pages": ["B"]}), encoding="utf-8")
        status = {"semantic_status": "index_missing", "active_model": "bge-m3"}
        vec = [1.0] + [0.0] * (semantic.MODEL_SPECS["bge-m3"].dim - 1)
        def passage_encoder(paths, model, batch):
            self.sent.extend(batch)
            return [vec for _ in batch]
        with patch.object(cli, "get_semantic_status", return_value=status), \
             patch.object(semantic, "encode_passages_smart", side_effect=passage_encoder), \
             patch.object(cli, "encode_queries_smart", return_value=[vec]) as query_encoder:
            raw, result = self.run_cli(
                "recall", "--cards", "--query", "first", "--rules", str(temp_rules), "--max-chars", "1000",
            )
            self.assertEqual(result["semantic_status"], "hybrid_rrf")
            self.assertEqual(result["budget"]["returned_chars"], len(raw))
            self.assertLessEqual(len(raw), 1000)
            self.assertTrue(any("first" in t for t in self.sent))
            self.assertFalse(any("second" in t or "draft" in t for t in self.sent))
            self.assertNotIn("removed_items", raw)
            self.assertNotIn("candidates", result)
            query_encoder.reset_mock()
            self.run_cli("recall", "--cards", "--query", "first", "--topic", "absent")
            query_encoder.assert_not_called()

    def test_approved_ai_is_formal_and_unapproved_ai_is_a_candidate(self):
        approved = self.add("approved", kind="ai_inference")
        legacy = self.add("legacy", kind="ai_inference")
        self.conn.execute(
            "UPDATE knowledge_items SET unverified_notes_json=? WHERE knowledge_id=?",
            (json.dumps(["pending approval:user_approved"]), legacy),
        )
        self.conn.commit()
        counts = build_dynamic_resume(self.conn, self.paths, self.gid, self.rules)["counts"]
        self.assertEqual((counts["formal"], counts["candidate"], counts["legacy_unapproved_ai"]), (1, 1, 1))
        _, catalog = self.run_cli("recall", "--catalog")
        self.assertEqual(catalog["counts"]["formal"], 1)
        self.assertEqual(catalog["counts"]["candidate"], 1)
        for candidates_only, expected in [(True, legacy), (False, approved)]:
            sem = semantic.compute_semantic_allowed_ids(
                self.conn, self.gid, self.rules, candidates_only=candidates_only,
            )
            self.assertEqual(sem, {expected})
            rec, _ = recall_active_knowledge_with_budget(
                self.conn, self.gid, effective_rules=self.rules, candidates_only=candidates_only,
            )
            self.assertEqual([r["knowledge_id"] for r in rec], [expected])

    def test_hidden_targets_and_counts_absent_from_recall_and_markdown(self):
        old = self.add("former", "B")
        new = self.add("current")
        self.add("hidden", "B", topic="HiddenTopic")
        self.conn.execute("UPDATE knowledge_items SET supersedes_id=? WHERE knowledge_id=?", (old, new))
        self.conn.commit()
        items, _ = recall_active_knowledge_with_budget(self.conn, self.gid, effective_rules=self.rules, target_ids=[new])
        self.assertEqual(items[0]["supersedes_id"], old)
        items, stats = recall_active_knowledge_with_budget(self.conn, self.gid, effective_rules=self.only_a)
        self.assertEqual([item["knowledge_id"] for item in items], [new])
        self.assertNotIn(old, json.dumps(items))
        self.assertNotIn("blocked_by_rules", stats)
        for topic in ("Shared", "HiddenTopic"):
            path = render_l2_markdown(self.conn, self.paths.knowledge_dir, self.gid, topic, self.only_a)
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("已隔离", text)
            self.assertNotIn("former", text)
            self.assertNotIn("HiddenTopic", text)
            self.assertEqual("current" in text, topic == "Shared")

    def test_read_only_queries_do_not_migrate_or_rebuild_the_state_database(self):
        self.add("sample")
        self.conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('fts_built', '0')")
        self.conn.commit()
        version = self.conn.execute("PRAGMA data_version").fetchone()
        raw, obj = self.run_cli("recall", "--query", "sample")
        self.assertEqual(obj["count"], 1, raw)
        self.assertEqual(self.conn.execute("PRAGMA data_version").fetchone(), version)
        self.assertEqual(self.conn.execute("SELECT value FROM meta WHERE key='fts_built'").fetchone()[0], "0")
        ro = open_retrieval_store(self.paths.state_db)
        try:
            with self.assertRaises(sqlite3.OperationalError):
                ro.execute("DELETE FROM knowledge_items")
        finally:
            ro.close()
        self.conn.execute("UPDATE meta SET value='1' WHERE key='schema_version'")
        self.conn.commit()
        with self.assertRaisesRegex(RetrievalStoreError, "state_schema_incompatible"):
            open_retrieval_store(self.paths.state_db)
        out = io.StringIO()
        with redirect_stdout(out):
            code = cli.main(["recall", "--data-root", str(self.paths.data_root), "--json"])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out.getvalue())["error"], "state_schema_incompatible")
        self.assertEqual(self.conn.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()[0], "1")
        absent = self.root / "absent" / "state.db"
        with self.assertRaisesRegex(RetrievalStoreError, "state_db_uninitialized"):
            open_retrieval_store(absent)
        self.assertFalse(absent.parent.exists())

    def test_dirty_fts_fallback_preserves_short_query_groups(self):
        self.add("旧浇水规则")
        self.add("不要按日历判断")
        match = self.add("不要频繁浇水")
        ensure_fts_synced(self.conn)
        indexed, _ = self.run_cli("recall", "--cards", "--query", "不要频繁浇水")
        self.conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('fts_built', '0')")
        self.conn.commit()
        scanned, _ = self.run_cli("recall", "--cards", "--query", "不要频繁浇水")
        for raw in (indexed, scanned):
            self.assertEqual([c["id"] for c in json.loads(raw)["items"]], [match[:8]])

    def test_recall_filters_sources_before_loading_text_or_cues_on_all_paths(self):
        keep = self.add("sample first")
        hidden = self.add("sample second", "B")
        ensure_fts_synced(self.conn)
        queries = []
        self.conn.set_trace_callback(queries.append)
        for options in ({}, {"target_ids": [keep, hidden]}, {"query": "sample"}):
            rows, _ = recall_active_knowledge_with_budget(self.conn, self.gid, effective_rules=self.only_a, **options)
            self.assertEqual([item["knowledge_id"] for item in rows], [keep])
        with patch.object(knowledge, "ensure_fts_synced", return_value=False):
            rows, _ = recall_active_knowledge_with_budget(self.conn, self.gid, effective_rules=self.only_a, query="sample")
            self.assertEqual([item["knowledge_id"] for item in rows], [keep])
        self.conn.set_trace_callback(None)
        content_reads = [q for q in queries if "content," in q or "cue_text" in q]
        self.assertTrue(content_reads)
        for query in content_reads:
            self.assertIn("knowledge_id IN", query)
            self.assertNotIn(hidden, query)

    def test_image_scope_is_checked_against_catalog_before_output_or_encoding(self):
        kid = self.add("synthetic illustration")
        self.conn.execute(
            """INSERT INTO image_evidence(knowledge_id, graph_id, source_page, relative_path,
                      size_bytes, mtime_ns, content_hash, verified_at)
               VALUES (?, ?, 'B', 'example.png', 1, 1, 'synthetic', 'now')""", (kid, self.gid),
        )
        self.conn.execute("UPDATE catalog_state SET scope_state='reference' WHERE page='B'")
        self.conn.commit()
        for cmd in (("recall",), ("recall", "--cards"), ("recall", "--catalog"), ("resume",)):
            raw, obj = self.run_cli(*cmd)
            self.assertNotIn("illustration", raw)
            self.assertNotIn("example.png", raw)
            if "counts" in obj:
                self.assertEqual(obj["counts"]["total"], 0)
        self.assertEqual(self.sync()["encoded_items"], 0)
        self.assertEqual(self.sent, [])
        path = render_l2_markdown(self.conn, self.paths.knowledge_dir, self.gid, "Shared", self.rules)
        self.assertEqual(path.read_text(encoding="utf-8"), "")

    def test_impossible_card_budget_reports_exact_minimum(self):
        self.add("entry")
        raw, obj = self.run_cli("recall", "--cards", "--max-chars", "10")
        self.assertEqual(obj["budget"]["returned_chars"], len(raw))
        self.assertEqual(obj["budget"]["omission_reason"], "budget_too_small")
        self.assertTrue(obj["budget"]["budget_exceeded"])
        minimum = obj["budget"]["min_budget_for_empty"]
        raw_min, at_min = self.run_cli("recall", "--cards", "--max-chars", str(minimum))
        self.assertEqual(len(raw_min), minimum)
        self.assertEqual(at_min["items"], [])
        self.assertEqual(at_min["budget"]["omitted_count"], 1)

    def test_complete_card_json_obeys_budget_and_never_splits_a_card(self):
        for i in range(10):
            self.add(f'中文引号 "{i}"', kind="candidate")
        for cap in (120, 450, 1000, 2000):
            raw, obj = self.run_cli(
                "recall", "--cards", "--candidates-only", "--max-chars", str(cap),
            )
            self.assertLessEqual(len(raw), cap)
            self.assertEqual(obj["budget"]["returned_chars"], len(raw))
            self.assertEqual(obj["budget"]["omitted_count"] + len(obj["candidates"]), 10)
            if cap >= 1000:
                self.assertTrue(obj["candidates"])
                self.assertEqual(obj["role"], "index_cards_expand_before_deciding")
                for card in obj["candidates"]:
                    self.assertIn("id", card)
                    self.assertTrue(card["t"].endswith('"'))


if __name__ == "__main__":
    unittest.main()
