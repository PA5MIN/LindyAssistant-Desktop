"""CLI regressions for isolated rules, coverage, and launcher behavior."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lindy_assistant.fsutil import file_lock


class BoundaryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data = self.root / "store"
        self.pages = self.root / "graph" / "pages"
        self.pages.mkdir(parents=True)
        self.ref = "11111111-2222-3333-4444-555555555555"
        (self.pages / "Garden.md").write_text(f"- Before watering (({self.ref}))\n", encoding="utf-8")
        self.write_source("Check soil")
        self.rules = self.root / "policy.json"
        self.rules.write_text(json.dumps({"core_pages": ["Garden", "Water"]}), encoding="utf-8")
        self.narrow = self.root / "narrow.json"
        self.narrow.write_text('{"reference_pages":["Water"]}', encoding="utf-8")
        self.cli("graph-add", "--path", self.pages.parent, "--default")
        self.cli("rules-set", "--rules", self.rules)
        self.cli("scan")

    def write_source(self, value):
        (self.pages / "Water.md").write_text(f"- {value}\n  id:: {self.ref}\n", encoding="utf-8")

    def cli(self, *args, expected=0):
        p = subprocess.run([sys.executable, ROOT / "LindyAssistant/run_lindy.py", *args,
                            "--data-root", self.data, "--json"], text=True, capture_output=True, encoding="utf-8")
        self.assertEqual(p.returncode, expected, (args[0], p.stderr[-200:]))
        return json.loads(p.stdout)

    def test_missing_persisted_policy_blocks_temporary_override(self):
        next((self.data / "rules").glob("*.json")).rename(self.root / "saved.json")
        for cmd in [("recall",), ("read", "--page", "Garden"), ("scan",), ("resume",)]:
            result = self.cli(*cmd, "--rules", self.rules, expected=2)
            self.assertEqual(result["error"], "rules_missing_unexpectedly")

    def test_reference_cannot_grant_an_unlisted_page(self):
        self.narrow.write_text('{"reference_pages":["Other"]}', encoding="utf-8")
        response = self.cli("read", "--page", "Other", "--rules", self.narrow, expected=2)
        self.assertEqual(response["status"], "denied")
        self.assertEqual(response["scope_state"], "catalog_only")

    def test_temporary_scan_cannot_permanently_isolate(self):
        fp = self.cli("read", "--page", "Water")["fingerprint"]
        self.cli("ingest", "--topic", "T", "--title", "Check", "--content", "Test",
                 "--kind", "experience", "--source-page", "Water", "--source-fp", fp)
        self.assertEqual(self.cli("recall")["count"], 1)
        self.assertTrue(self.cli("scan", "--rules", self.narrow, "--preview")["read_only"])
        limited = self.cli("scan", "--rules", self.narrow, expected=2)
        self.assertEqual(limited["error"], "temporary_scope_requires_preview")
        self.cli("scan")
        self.assertEqual(self.cli("recall")["count"], 1)

    def test_incremental_expansion_rechecks_dependencies(self):
        def read(mode, *options):
            return self.cli("read-batch", "--pages", "Garden", "--mode", mode, *options)
        read("deep")
        first = read("incremental", "--expand")
        self.assertIn("Check soil", first["shared_blocks"][self.ref]["text"])
        self.write_source("Check roots first")
        self.cli("scan")
        next_read = read("incremental", "--expand")
        self.assertIn("Check roots first", next_read["shared_blocks"][self.ref]["text"])

    def test_launcher_lock_failure_is_machine_readable(self):
        with file_lock(self.data / "checkpoints" / "occupied.lock"):
            out = self.cli("task-save", "--task-id", "occupied", "--goal", "Review", expected=4)
            self.assertEqual(out["status"], "busy")


if __name__ == "__main__":
    unittest.main()
