"""CLI regressions for graph-bound handoff and recoverable local snapshots."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zipfile
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lindy_assistant import __schema_version__  # noqa: E402


class HandoffTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="lindy-handoff-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.data = self.root / "sample store"
        self.db = self.data / "state.db"
        self.archive = self.root / "snapshot.zip"
        self.target = self.root / "restored"

    def cli(self, *args, rc=0):
        opts = () if args[0] in ("backup-verify", "backup-restore") else ("--data-root", self.data)
        proc = subprocess.run(
            [sys.executable, ROOT / "LindyAssistant" / "run_lindy.py", *args, *opts, "--json"],
            cwd=self.root, capture_output=True, text=True, encoding="utf-8", timeout=30,
        )
        self.assertEqual(proc.returncode, rc, (args[0], proc.stderr))
        result = json.loads(proc.stdout)
        self.assertEqual(result["ok"], rc == 0)
        return result

    def graph(self, name):
        graph = self.root / name
        (graph / "pages").mkdir(parents=True)
        (graph / "pages" / "Example.md").write_text("- Synthetic entry\n", encoding="utf-8")
        self.cli("graph-add", "--path", graph, "--name", name)

    def configure(self):
        self.graph("Alpha")
        self.set_rules({"core_pages": ["Example"]})
        self.cli("scan")

    def set_rules(self, rules):
        src = self.root / "test-rules.json"
        src.write_text(json.dumps(rules), encoding="utf-8")
        self.cli("rules-set", "--rules", src)

    def test_graph_ownership_precedes_revision_checks(self):
        self.graph("Alpha")
        self.graph("Beta")
        args = ("--task-id", "review")
        self.cli("task-save", *args, "--graph", "Alpha", "--goal", "Plan A", "--agent", "Agent-A")
        cross = self.cli("task-show", *args, "--graph", "Beta", rc=4)
        self.assertEqual(cross["status"], "not_found")
        for extra in ((), ("--expected-rev", "1")):
            rejected = self.cli("task-save", *args, "--graph", "Beta", *extra, rc=2)
            self.assertNotIn("Agent-A", json.dumps(rejected))
            self.assertNotIn("Plan A", json.dumps(rejected))
            self.assertNotIn("current_rev", rejected["checkpoint"])
        self.assertEqual(self.cli("task-list", "--graph", "Beta")["tasks"], [])
        own = self.cli("task-show", *args, "--graph", "Alpha")["checkpoint"]
        self.assertEqual((own["goal"], own["revision"]), ("Plan A", 1))
        self.assertFalse(self.db.exists())

    def test_save_does_not_republish_redacted_fields(self):
        self.configure()
        args = ("--task-id", "prep")
        self.cli("task-save", *args, "--pending", "Example", "--goal", "Earlier goal",
                 "--next-step", "Earlier step", "--open-questions", "Earlier question")
        self.set_rules({"catalog_only_pages": ["Example"]})
        before = self.cli("task-show", *args)["checkpoint"]
        self.assertTrue(before["restricted_free_text"])
        updated = self.cli("task-save", *args, "--status", "done", "--expected-rev", "1")
        self.assertEqual(updated["checkpoint"]["revision"], 2)
        self.assertNotIn("Earlier", json.dumps(updated))
        self.assertNotIn("Earlier", json.dumps(self.cli("task-list")))
        self.assertNotIn("Earlier", json.dumps(self.cli("task-show", *args)))
        self.cli("task-save", *args, "--expected-rev", "2", "--pending", rc=2)
        reloaded = self.cli("task-show", *args)["checkpoint"]
        self.assertEqual(reloaded["revision"], 2)
        self.assertNotIn("Earlier", json.dumps(reloaded))

    def test_malformed_task_does_not_get_overwritten_or_archived(self):
        self.graph("Alpha")
        self.cli("task-save", "--task-id", "../outside", rc=2)
        self.cli("task-show", "--task-id", "../outside", rc=2)
        args = ("--task-id", "broken")
        self.cli("task-save", *args, "--goal", "Keep")
        checkpoint = self.data / "checkpoints" / "broken.json"
        record = json.loads(checkpoint.read_text(encoding="utf-8"))
        record["pending_pages"] = 7
        checkpoint.write_text(json.dumps(record), encoding="utf-8")
        self.cli("task-show", *args, rc=4)
        self.assertEqual(self.cli("task-list")["tasks"], [])
        self.cli("task-save", *args, "--expected-rev", "1", rc=2)
        self.assertEqual(json.loads(checkpoint.read_text(encoding="utf-8")), record)
        self.cli("backup-export", "--out", self.archive, rc=2)
        self.assertFalse(self.archive.exists())

    def test_checkpoint_reads_do_not_migrate_existing_database(self):
        self.configure()
        self.cli("task-save", "--task-id", "read", "--goal", "Read only", "--completed", "Example")
        old_version = str(__schema_version__ - 1)
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("UPDATE meta SET value=? WHERE key='schema_version'", (old_version,))
            db.commit()
        saved = self.db.read_bytes()
        self.cli("task-show", "--task-id", "unknown", rc=4)
        shown = self.cli("task-show", "--task-id", "read")["checkpoint"]
        self.assertEqual(shown["goal"], "Read only")
        self.assertEqual(len(self.cli("task-list")["tasks"]), 1)
        self.assertFalse(list(self.data.glob("*.bak-v*")))
        self.assertTrue(self.db.read_bytes() == saved)

    def test_broken_database_cannot_replace_last_good_backup(self):
        self.configure()
        self.cli("backup-export", "--out", self.archive)
        good = self.archive.read_bytes()
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("UPDATE meta SET value=? WHERE key='schema_version'", (str(__schema_version__ + 1),))
            db.commit()
        self.cli("backup-export", "--out", self.archive, rc=2)
        self.assertTrue(self.archive.read_bytes() == good)
        for bad in (b"", b"broken synthetic database"):
            with self.subTest(size=len(bad)):
                self.db.write_bytes(bad)
                self.cli("backup-export", "--out", self.archive, rc=2)
                self.assertTrue(self.archive.read_bytes() == good)

    def test_previous_schema_migrates_in_staging_only(self):
        self.configure()
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("UPDATE meta SET value=? WHERE key='schema_version'", (str(__schema_version__ - 1),))
            db.execute("DROP TABLE knowledge_cue_meta")
            db.commit()
        before = self.db.read_bytes()
        self.cli("backup-export", "--out", self.archive)
        self.cli("backup-verify", "--archive", self.archive)
        self.cli("backup-restore", "--archive", self.archive, "--target-data-root", self.target)
        self.assertTrue(self.db.read_bytes() == before)
        self.assertFalse(list(self.data.glob("*.bak-v*")))
        with closing(sqlite3.connect(self.target / "state.db")) as db:
            version = db.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()[0]
            self.assertEqual(int(version), __schema_version__)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM knowledge_cue_meta").fetchone()[0], 0)

    def repack(self, db_blob):
        with zipfile.ZipFile(self.archive) as zf:
            content = {name: zf.read(name) for name in zf.namelist()}
        manifest = json.loads(content["manifest.json"])
        manifest["files"]["state.db"] = {
            "sha256": hashlib.sha256(db_blob).hexdigest(),
            "size_bytes": len(db_blob),
        }
        content["manifest.json"] = json.dumps(manifest).encode()
        content["state.db"] = db_blob
        with zipfile.ZipFile(self.archive, "w") as zf:
            for name, blob in content.items():
                zf.writestr(name, blob)

    def test_verify_checks_database_not_only_manifest(self):
        self.configure()
        self.cli("backup-export", "--out", self.archive)
        self.target.mkdir()
        valid = self.db.read_bytes()
        for change in ("future", "no_tables", "bad_columns", "empty"):
            with self.subTest(change=change):
                sample = self.root / f"{change}.db"
                sample.write_bytes(valid)
                if change == "empty":
                    sample.write_bytes(b"")
                else:
                    with closing(sqlite3.connect(sample)) as db:
                        if change == "future":
                            db.execute("UPDATE meta SET value=? WHERE key='schema_version'", (str(__schema_version__ + 1),))
                        elif change == "bad_columns":
                            db.execute("DROP TABLE knowledge_sources")
                            db.execute("CREATE TABLE knowledge_sources(knowledge_id TEXT)")
                        else:
                            db.execute("DROP TABLE knowledge_sources")
                        db.commit()
                self.repack(sample.read_bytes())
                self.cli("backup-verify", "--archive", self.archive, rc=2)
                self.cli("backup-restore", "--archive", self.archive, "--target-data-root", self.target, rc=2)
                self.assertEqual(list(self.target.iterdir()), [])

    def test_failed_rebuild_keeps_destination_available_for_retry(self):
        self.configure()
        fp = self.cli("read", "--page", "Example")["fingerprint"]
        self.cli("ingest", "--topic", "Demo", "--title", "Test", "--content", "Entry",
                 "--kind", "experience", "--source-page", "Example", "--source-fp", fp)
        self.cli("backup-export", "--out", self.archive)
        valid = self.archive.read_bytes()
        broken = self.root / "broken-row.db"
        with zipfile.ZipFile(self.archive) as zf:
            broken.write_bytes(zf.read("state.db"))
        with closing(sqlite3.connect(broken)) as db:
            db.execute("UPDATE knowledge_items SET conditions_json='invalid'")
            db.commit()
        self.repack(broken.read_bytes())
        self.cli("backup-restore", "--archive", self.archive, "--target-data-root", self.target, rc=2)
        self.assertFalse(self.target.exists())
        self.archive.write_bytes(valid)
        self.target.mkdir()
        self.cli("backup-verify", "--archive", self.archive)
        restored = self.cli("backup-restore", "--archive", self.archive, "--target-data-root", self.target)
        self.assertEqual(restored["rebuilt_topics"], 1)
        self.assertEqual(restored["unverified_graphs"], ["Alpha"])
        self.assertTrue(any((self.target / "knowledge").glob("L2-*.md")))

        self.set_rules({"exclude_pages": ["Example"]})
        self.cli("backup-export", "--out", self.archive)
        other = self.root / "restricted"
        restricted = self.cli("backup-restore", "--archive", self.archive, "--target-data-root", other)
        self.assertEqual(restricted["rebuilt_topics"], 0)
        self.assertFalse(any((other / "knowledge").glob("L2-*.md")))


if __name__ == "__main__":
    unittest.main()
