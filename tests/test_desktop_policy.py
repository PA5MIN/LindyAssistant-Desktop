"""Synthetic policy publication and scan interleavings, including pre-scan stores."""
from __future__ import annotations

import io
import json
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing, redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lindy_assistant import __main__ as cli, permissions
from lindy_assistant.locator import build_page_index, load_page_index_cache
from lindy_assistant.md_parse import walk_vault_files
from lindy_assistant.paths import resolve_paths
from lindy_assistant.relation_index import _page_visible_for_rules
from lindy_assistant.scope import ScopeRules, classify_page, graph_rules_path, save_persisted_rules


class PolicyTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.paths = resolve_paths(root / "data")
        self.pages = root / "notes" / "pages"
        self.pages.mkdir(parents=True)
        for name in ("Blue", "Orange"):
            (self.pages / (name + ".md")).write_text("A synthetic page", encoding="utf-8")
        self.rules = root / "policy.json"
        self.rules.write_text('{"core_pages":["Blue","Orange"]}', encoding="utf-8")
        self.restricted = ScopeRules(core_pages=["Blue"], exclude_pages=["Orange"])
        self.gid = self.call("graph-add", "--path", self.pages.parent, "--default")["graph"]["graph_id"]
        self.policy = graph_rules_path(self.paths.data_root, self.gid)
        self.cache = self.paths.cache_root / f"page_index_{self.gid}.json"

    def call(self, *args, expected=0):
        output = io.StringIO()
        with redirect_stdout(output):
            rc = cli.main([*map(str, args), "--data-root", str(self.paths.data_root), "--json"])
        self.assertEqual(expected, rc, args[0])
        return json.loads(output.getvalue())

    def test_first_policy_is_remembered_before_any_scan(self):
        self.assertFalse(self.paths.state_db.exists())
        self.call("scan", "--preview", "--rules", self.rules)
        self.assertFalse(self.paths.state_db.exists())
        restricted = self.pages.parent / "restricted.json"
        restricted.write_text('{"exclude_pages":["Orange"]}', encoding="utf-8")
        self.call("rules-set", "--rules", restricted)
        self.assertFalse(self.paths.state_db.exists())
        self.policy.rename(self.policy.with_suffix(".saved"))
        for args in (("read", "--page", "Orange"), ("scan", "--preview"), ("scan",)):
            with self.subTest(cmd=args[0]):
                result = self.call(*args, "--rules", self.rules, expected=2)
                self.assertEqual("rules_missing_unexpectedly", result["error"])
        self.assertEqual("rules_missing_unexpectedly", self.call("rules-show", expected=2)["rules_status"])
        self.assertEqual("rules_missing_unexpectedly", self.call("doctor")["default_graph_rules_status"])
        self.assertEqual(0, self.call("recall")["count"])
        self.assertFalse(self.paths.state_db.exists())
        self.assertFalse(self.cache.exists())
        self.call("rules-set", "--rules", restricted)
        self.assertEqual(1, self.call("scan")["discovered_count"])

    def test_first_policy_is_remembered_if_the_store_already_exists(self):
        self.call("scan")
        # A new workspace may save its policy before recording it in the shared database.
        save_persisted_rules(self.paths.data_root, self.gid, self.restricted)
        self.policy.rename(self.policy.with_suffix(".saved"))
        result = self.call("scan", "--preview", "--rules", self.rules, expected=2)
        self.assertEqual("rules_missing_unexpectedly", result["error"])

    def test_restricted_file_cannot_be_read_through_a_second_link_or_old_cache(self):
        self.rules.write_text('{"core_pages":["Blue"], "exclude_pages":["Orange"]}', encoding="utf-8")
        self.call("rules-set", "--rules", self.rules)
        self.call("scan")
        cached = load_page_index_cache(self.cache, self.gid, self.pages.parent, rules=self.restricted)
        self.assertIsNotNone(cached.resolve("Blue")[0])
        (self.pages / "Blue.md").unlink()
        try:
            (self.pages / "Blue.md").hardlink_to(self.pages / "Orange.md")
        except OSError as exc:
            self.skipTest(str(exc))
        self.assertIsNone(cached.resolve("Blue")[0])
        fresh = build_page_index(self.pages.parent, rules=self.restricted)
        self.assertIsNone(fresh.resolve("Blue")[0])
        walk = walk_vault_files(self.pages.parent, "logseq", is_excluded_fn=lambda _, stem: stem == "Orange")
        self.assertEqual(len(walk.files), 0)
        with patch.object(cli, "looks_binary_file", side_effect=AssertionError("shared body probe")):
            self.assertEqual(self.call("scan")["discovered_count"], 0)

    def test_cache_cannot_map_an_allowed_name_to_another_filename(self):
        self.rules.write_text('{"core_pages":["Blue"], "exclude_pages":["Orange"]}', encoding="utf-8")
        self.call("rules-set", "--rules", self.rules)
        self.call("scan")
        data = json.loads(self.cache.read_text(encoding="utf-8"))
        data["rel_paths"]["Blue"] = "pages/Orange.md"
        self.cache.write_text(json.dumps(data), encoding="utf-8")
        self.assertIsNone(load_page_index_cache(self.cache, self.gid, self.pages.parent, rules=self.restricted))

    def test_relation_index_and_page_reader_apply_identical_name_restrictions(self):
        for spelling in ("Café", "Cafe\u0301", "Caf%C3%A9", "Cafe%CC%81", "Garden___Café"):
            name = "Garden/Café" if "___" in spelling else "Café"
            for field, expected in (("exclude_pages", "exclude"), ("exclude_prefixes", "exclude"),
                                    ("catalog_only_pages", "catalog_only")):
                with self.subTest(field=field, spelling=spelling):
                    policy = ScopeRules(core_pages=[spelling], **{field: [name]})
                    self.assertEqual(expected, classify_page(spelling, policy))
                    self.assertEqual(expected, _page_visible_for_rules(spelling, spelling, policy))
        self.assertEqual("catalog_only", classify_page("Cafe\u0301", ScopeRules(core_pages=["Café"])))

    def test_policy_change_after_discovery_stops_preview_and_scan(self):
        build_index = cli.build_page_index

        def publish_after_walk(*args, **kwargs):
            index = build_index(*args, **kwargs)
            permissions.publish_rules(self.paths, self.gid, self.restricted)
            return index

        for flags in [(), ("--preview", "--details")]:
            with self.subTest(preview=bool(flags)):
                self.call("rules-set", "--rules", self.rules)
                with patch.object(cli, "build_page_index", publish_after_walk), \
                        patch.object(cli, "looks_binary_file", side_effect=AssertionError("stale body probe")):
                    result = self.call("scan", *flags, expected=4)
                self.assertEqual("scan_rules_changed", result["error"])
                self.assertNotIn("valid_pages", result)
                self.assertFalse(self.cache.exists())
                self.assertEqual(1, self.call("scan")["discovered_count"])
                self.assertNotIn("Orange", self.cache.read_text(encoding="utf-8"))

    def test_out_of_band_policy_change_cancels_scan_without_publication(self):
        self.call("rules-set", "--rules", self.rules)
        header_probe = cli.looks_binary_file
        read_text = Path.read_text
        probes = []

        def change_policy(path):
            result = header_probe(path)
            probes.append(path.name)
            if len(probes) == 1:
                save_persisted_rules(self.paths.data_root, self.gid, ScopeRules())
            return result

        def guard_body(path, *args, **kwargs):
            if probes and path.parent == self.pages:
                self.fail("restricted body read after a policy change")
            return read_text(path, *args, **kwargs)

        with patch.object(cli, "looks_binary_file", change_policy), patch.object(Path, "read_text", guard_body):
            result = self.call("scan", expected=4)
        self.assertEqual("scan_rules_changed", result["error"])
        self.assertFalse(self.cache.exists())
        self.assertEqual(1, len(probes))
        with closing(sqlite3.connect(self.paths.state_db)) as conn:
            self.assertFalse(conn.execute("SELECT 1 FROM catalog_state").fetchone())
        self.assertEqual(0, self.call("scan")["body_loaded_count"])

    def test_replacement_during_cache_publication_discards_stale_index(self):
        self.call("rules-set", "--rules", self.rules)
        save_index = cli.save_page_index_cache

        def swap_after_write(*args):
            save_index(*args)
            save_persisted_rules(self.paths.data_root, self.gid, self.restricted)

        with patch.object(cli, "save_page_index_cache", swap_after_write):
            result = self.call("scan", expected=4)
        self.assertEqual("scan_rules_changed", result["error"])
        self.assertFalse(self.cache.exists())
        self.policy.rename(self.policy.with_suffix(".saved"))
        self.assertEqual("rules_missing_unexpectedly", self.call("scan", expected=2)["error"])

    def test_busy_writer_never_partially_publishes_a_policy(self):
        self.call("rules-set", "--rules", self.rules)
        self.call("scan")
        before = self.policy.read_bytes()
        restricted = self.pages.parent / "restricted.json"
        restricted.write_text("{}", encoding="utf-8")
        with closing(sqlite3.connect(self.paths.state_db)) as db:
            db.execute("BEGIN IMMEDIATE")
            # Keep the test deterministic by doing a non-waiting SQLite lock attempt.
            with patch.object(permissions, "open_store", lambda db_path: sqlite3.connect(db_path, timeout=0)):
                for args in [("rules-set", "--rules", restricted), ("scan",)]:
                    out = self.call(*args, expected=4)
                    self.assertEqual(("busy", "catalog_busy"), (out["status"], out["error"]))
            self.assertEqual(before, self.policy.read_bytes())
        self.call("rules-set", "--rules", restricted)
        self.assertFalse(self.cache.exists())


if __name__ == "__main__":
    unittest.main()
