"""Synthetic CLI and SQLite regressions for evidence eligibility and concurrent edits."""
from __future__ import annotations

import hashlib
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

from lindy_assistant.__main__ import main
from lindy_assistant.images import ImageEvidence
from lindy_assistant.knowledge import EvidenceSource, KnowledgeItem, ingest_l2_item, record_manual_correction
from lindy_assistant.scope import ScopeRules


class WriteTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.data = self.root / "data"
        self.pages = self.root / "garden" / "pages"
        self.pages.mkdir(parents=True)
        (self.pages / "Guide.md").write_text("- Check the soil\n  - {{embed [[Plant]]}}\n", encoding="utf-8")
        (self.pages / "Index.md").write_text("- {{embed [[Guide]]}}\n", encoding="utf-8")
        (self.pages / "Plant.md").write_text("- Water the pot\n", encoding="utf-8")
        (self.pages / "Photo.md").write_text("- ![pot](../assets/pot.png)\n", encoding="utf-8")
        image = self.pages.parent / "assets" / "pot.png"
        image.parent.mkdir()
        image.write_bytes(b"\x89PNG\r\n\x1a\nfixture")
        self.digest = hashlib.sha256(image.read_bytes()).hexdigest()
        self.image_arg = json.dumps([{"page": "Photo", "path": "../assets/pot.png", "sha256": self.digest}])
        initial_rules = self.root / "initial.json"
        initial_rules.write_text(json.dumps({"core_pages": ["Index", "Guide", "Plant", "Photo"]}), encoding="utf-8")
        self.run_cli("graph-add", "--name", "Garden", "--path", str(self.pages.parent), "--default")
        self.gid = self.run_cli("rules-set", "--rules", str(initial_rules))["graph_id"]
        self.run_cli("scan")
        self.fp = self.run_cli("read", "--page", "Plant")["fingerprint"]

    def run_cli(self, *args: str, rc: int = 0) -> dict:
        out = io.StringIO()
        with redirect_stdout(out):
            actual = main([*args, "--data-root", str(self.data), "--json"])
        self.assertEqual(actual, rc, args[0])
        return json.loads(out.getvalue())

    def ingest(self, title: str, *args: str, rc: int = 0) -> str:
        return self.run_cli(
            "ingest", "--topic", "Garden", "--title", title, "--content", "Check the soil.",
            "--source-page", "Plant", "--source-fp", self.fp, "--kind", "experience", *args, rc=rc,
        )["result"]

    def test_changing_source_cannot_carry_inherited_private_fields_across_scopes(self):
        limits = self.root / "narrow.json"
        limits.write_text(json.dumps({"catalog_only_pages": ["Plant"]}), encoding="utf-8")
        normal = self.ingest("Source", "--conditions", "Previously recorded condition")
        correction = self.run_cli("correct", "--source-page", "Plant", "--topic", "Garden",
                                  "--title", "Override", "--content", "Review",
                                  "--conditions", "Previously recorded condition")["knowledge_id"]
        for command, kid, flags in [
            ("ingest", normal, ["--kind", "experience"]), ("correct", correction, [])
        ]:
            with self.subTest(command=command):
                denied = self.run_cli(command, "--dialogue-source", "--topic", "Rewritten",
                                      "--title", "New", "--content", "Independent",
                                      "--revise-id", kid, "--expected-rev", "1",
                                      "--rules", str(limits), *flags, rc=2)
                self.assertEqual(denied["result"], "source_revoked_by_rules")
                denied = self.run_cli("retract", "--id", kid, "--expected-rev", "1",
                                      "--rules", str(limits), rc=2)
                self.assertNotIn("Previously recorded", json.dumps(denied))
                self.assertEqual(self.run_cli("recall", "--id", kid)["items"][0]["revision"], 1)
        self.assertEqual(self.run_cli("recall", "--rules", str(limits))["items"], [])

    def test_temporary_restriction_precedes_dependency_io(self) -> None:
        info = self.run_cli("read", "--page", "Guide")
        primary = self.run_cli("read", "--page", "Guide", "--no-expand")["primary_fingerprint"]
        limits = self.root / "limits.json"
        limits.write_text(json.dumps({"catalog_only_pages": ["Plant"]}), encoding="utf-8")
        original = Path.open

        def guard(path, *args, **kwargs):
            self.assertNotEqual(path, self.pages / "Plant.md", "access to restricted dependency")
            return original(path, *args, **kwargs)

        with patch.object(Path, "open", guard):
            for fp, flags in [(info["fingerprint"], []), (primary, ["--primary-only"]),
                              (primary, ["--primary-only", "--independent-primary-evidence"])]:
                with self.subTest(flags=flags):
                    reply = self.run_cli(
                        "ingest", "--topic", "Garden", "--title", "Rule", "--content", "Check the soil.",
                        "--source-page", "Guide", "--source-fp", fp, "--rules", str(limits),
                        "--kind", "candidate" if len(flags) > 1 else "experience", *flags, rc=2,
                    )
                    self.assertNotIn("Plant", reply["result"])
        result = self.run_cli("recall", "--include-candidates")
        self.assertEqual((result["items"], result["candidates"]), ([], []))

    def test_core_rechecks_transitive_primary_and_supplemental_permissions(self) -> None:
        index = self.run_cli("read", "--page", "Index", "--no-expand")["primary_fingerprint"]
        photo = self.run_cli("read", "--page", "Photo", "--no-expand")["primary_fingerprint"]
        rules = ScopeRules(core_pages=["Index", "Guide", "Photo"], exclude_pages=["Plant"])
        for source, fp, extra in [
            ("Index", index, []),
            ("Photo", photo, [EvidenceSource(page="Index", fingerprint=index)]),
        ]:
            item = KnowledgeItem("Garden", "Index", "New.", "candidate", self.gid, source, fp, evidence=extra)
            with self.subTest(source=source), closing(sqlite3.connect(self.data / "state.db")) as conn:
                result = ingest_l2_item(
                    conn, self.data / "knowledge", item, primary_only=True,
                    independent_primary_evidence=True, effective_rules=rules, commit=False,
                )
                self.assertEqual(result, (False, "primary_only_blocked_by_restricted_dep"))
                self.assertFalse(conn.in_transaction)
                self.assertEqual(conn.execute("SELECT count(*) FROM knowledge_items").fetchone()[0], 0)

    def test_supersession_blocks_old_and_new_revision_writes(self) -> None:
        for explicit in (True, False):
            with self.subTest(explicit=explicit):
                title = "First" if explicit else "Second"
                kid = self.ingest(title)
                previous = self.run_cli("recall", "--id", kid)["items"][0]
                self.run_cli(
                    "correct", "--topic", "Garden", "--title", "Different" if explicit else title,
                    "--content", "Check drainage first.", "--source-page", "Plant",
                    *(["--supersedes-id", kid] if explicit else []),
                )
                rev = previous["revision"]
                with closing(sqlite3.connect(self.data / "state.db")) as conn:
                    self.assertEqual(conn.execute(
                        "SELECT status, revision FROM knowledge_items WHERE knowledge_id=?", (kid,)
                    ).fetchone(), ("superseded", rev + 1))
                for attempt in (rev, rev + 1):
                    reason = self.ingest(title, "--revise-id", kid, "--expected-rev", str(attempt), rc=2)
                    self.assertEqual(reason, "revise_target_superseded")
                if explicit:
                    self.assertEqual(self.ingest(title, rc=2), "previously_superseded_do_not_auto_recreate")
                self.assertNotIn(kid, [it["knowledge_id"] for it in self.run_cli("recall")["items"]])

    def test_explicit_clear_differs_from_omitted_supersedes_id(self) -> None:
        older = self.ingest("First")
        newer = self.ingest("Second", "--supersedes-id", older)
        for expected, extra in [(older, []), ("", ["--supersedes-id", ""])]:
            prev = self.run_cli("recall", "--id", newer)["items"][0]
            self.ingest("Revised", "--revise-id", newer, "--expected-rev", str(prev["revision"]), *extra)
            current = self.run_cli("recall", "--id", newer)["items"][0]
            self.assertEqual(current.get("supersedes_id", ""), expected)

    def test_guarded_correction_targets_the_reviewed_revision(self) -> None:
        kid = self.ingest("First")
        reviewed = self.run_cli("recall", "--id", kid)["items"][0]
        self.ingest("Edited", "--revise-id", kid, "--expected-rev", str(reviewed["revision"]))
        latest = self.run_cli("recall", "--id", kid)["items"][0]
        with closing(sqlite3.connect(self.data / "state.db")) as conn:
            def correct(target, revision, **options):
                return record_manual_correction(
                    conn, self.data / "knowledge", self.gid, "Garden", "Correction", "New.", "Plant",
                    supersedes_id=target, expected_target_rev=revision, agent="reviewer", **options,
                )

            with self.assertRaisesRegex(ValueError, "revision_conflict"):
                correct(kid, reviewed["revision"])
            with self.assertRaisesRegex(ValueError, "supersede_target_unavailable"):
                correct(kid, latest["revision"], conditional=True)
            self.assertFalse(conn.in_transaction)
            self.assertEqual(self.run_cli("recall")["items"][0]["title"], "Edited")
            correction = correct(kid, latest["revision"])
            for invalid in (kid, correction, None):
                with self.assertRaisesRegex(ValueError, "supersede_target_unavailable"):
                    correct(invalid, latest["revision"])
            self.assertEqual(conn.execute(
                "SELECT status, revision, updated_by FROM knowledge_items WHERE knowledge_id=?", (kid,)
            ).fetchone(), ("superseded", latest["revision"] + 1, "reviewer"))
            self.assertEqual(conn.execute("SELECT count(*) FROM knowledge_items").fetchone()[0], 2)
        self.assertEqual([it["knowledge_id"] for it in self.run_cli("recall")["items"]], [correction])

    def test_new_and_preserved_images_must_allow_distillation(self) -> None:
        limits = self.root / "limits.json"
        limits.write_text(json.dumps({"reference_pages": ["Photo"]}), encoding="utf-8")
        initial = self.ingest("Ordinary")
        allowed = self.ingest("With image", "--image-evidence-json", self.image_arg)
        corr = self.run_cli(
            "correct", "--topic", "Garden", "--title", "Correction", "--content", "Check twice.",
            "--source-page", "Plant", "--image-evidence-json", self.image_arg,
        )["knowledge_id"]
        for command, existing in [("ingest", None), ("correct", None), ("ingest", allowed), ("correct", corr)]:
            with self.subTest(command=command, revision=bool(existing)):
                flags = ["--kind", "experience", "--source-fp", self.fp] if command == "ingest" else []
                if existing:
                    prev = self.run_cli("recall", "--id", existing)["items"][0]
                    flags += ["--revise-id", existing, "--expected-rev", str(prev["revision"])]
                else:
                    flags += ["--image-evidence-json", self.image_arg]
                denied = self.run_cli(
                    command, "--topic", "Garden", "--title", "Ordinary", "--content", "New.",
                    "--source-page", "Plant", "--rules", str(limits), *flags, rc=2,
                )
                self.assertEqual(denied["result"], "image_source_page_revoked_by_rules")
        self.assertEqual({it["knowledge_id"] for it in self.run_cli("recall")["items"]}, {initial, allowed, corr})

    def test_image_authorization_checked_by_core_before_superseding(self) -> None:
        original = self.ingest("Ordinary")
        image = ImageEvidence("Photo", "assets/pot.png", self.digest)
        rules = ScopeRules(core_pages=["Plant"], reference_pages=["Photo"])
        with closing(sqlite3.connect(self.data / "state.db")) as conn:
            with self.assertRaisesRegex(ValueError, "image_source_page_revoked_by_rules"):
                record_manual_correction(
                    conn, self.data / "knowledge", self.gid, "Garden", "Ordinary", "New.", "Plant",
                    effective_rules=rules, image_evidence=[image],
                )
            item = KnowledgeItem("Garden", "Other", "Other.", "experience", self.gid, "Plant", self.fp)
            self.assertEqual(ingest_l2_item(
                conn, self.data / "knowledge", item, effective_rules=rules, image_evidence=[image],
            ), (False, "image_source_page_revoked_by_rules"))
        self.assertEqual([it["knowledge_id"] for it in self.run_cli("recall")["items"]], [original])

    def test_image_preflight_obeys_the_last_scan_even_after_rules_expand(self) -> None:
        with closing(sqlite3.connect(self.data / "state.db")) as conn, conn:
            conn.execute("UPDATE catalog_state SET scope_state='reference' WHERE page='Photo'")
        original = Path.open

        def guard(path, *args, **kwargs):
            self.assertNotIn(path, (self.pages / "Photo.md", self.pages.parent / "assets" / "pot.png"))
            return original(path, *args, **kwargs)

        with patch.object(Path, "open", guard):
            reason = self.ingest("New", "--image-evidence-json", self.image_arg, rc=2)
        self.assertEqual(reason, "image_source_page_revoked_by_rules")

    def test_temporary_scope_cannot_supersede_an_inaccessible_target(self) -> None:
        limits = self.root / "limits.json"
        limits.write_text(json.dumps({"exclude_pages": ["Photo"]}), encoding="utf-8")
        for explicit in (True, False):
            with self.subTest(explicit=explicit):
                title = "Aftercare" if explicit else "Repotting"
                kid = self.ingest(title, "--image-evidence-json", self.image_arg)
                before = self.run_cli("recall", "--id", kid)["items"][0]
                with closing(sqlite3.connect(self.data / "state.db")) as conn:
                    with self.assertRaisesRegex(ValueError, "supersede_target_unavailable"):
                        record_manual_correction(
                            conn, self.data / "knowledge", self.gid, "Garden", title, "New.", "Plant",
                            supersedes_id=kid, expected_target_rev=before["revision"],
                            effective_rules=ScopeRules(exclude_pages=["Photo"]),
                        )
                self.run_cli(
                    "correct", "--topic", "Garden", "--title", "Correction" if explicit else title,
                    "--content", "Water less.", "--source-page", "Plant", "--rules", str(limits),
                    *(["--supersedes-id", kid] if explicit else []),
                )
                self.assertEqual(self.run_cli("recall", "--id", kid)["items"], [before])

    def test_scan_wins_race_before_write_lock(self) -> None:
        db = self.data / "state.db"
        with closing(sqlite3.connect(db)) as writer, closing(sqlite3.connect(db)) as scanner:
            def rescan(event, operation, arg, database, trigger):
                if event == sqlite3.SQLITE_TRANSACTION and operation == "BEGIN":
                    with scanner:
                        scanner.execute("UPDATE catalog_state SET fingerprint='changed' WHERE page='Plant'")
                return sqlite3.SQLITE_OK

            writer.set_authorizer(rescan)
            item = KnowledgeItem("Garden", "Old", "Old.", "experience", self.gid, "Plant", self.fp)
            result = ingest_l2_item(writer, self.data / "knowledge", item)
            self.assertEqual(scanner.execute("SELECT fingerprint FROM catalog_state WHERE page='Plant'").fetchone(), ("changed",))
            self.assertEqual(result, (False, "source_fingerprint_mismatch"))
            self.assertFalse(writer.in_transaction)
        self.assertEqual(self.run_cli("recall")["items"], [])

    def test_supersession_rolls_back_if_correction_cannot_be_saved(self) -> None:
        kid = self.ingest("Original")
        previous = self.run_cli("recall", "--id", kid)["items"][0]
        with closing(sqlite3.connect(self.data / "state.db")) as conn:
            conn.execute("""
                CREATE TEMP TRIGGER reject_insert BEFORE INSERT ON knowledge_items
                BEGIN SELECT RAISE(ABORT, 'synthetic write failure'); END
            """)
            with self.assertRaisesRegex(sqlite3.IntegrityError, "synthetic write failure"):
                record_manual_correction(
                    conn, self.data / "knowledge", self.gid, "Garden", "Correction", "New.", "Plant",
                    supersedes_id=kid, expected_target_rev=previous["revision"],
                )
            self.assertFalse(conn.in_transaction)
        self.assertEqual(self.run_cli("recall", "--id", kid)["items"], [previous])


if __name__ == "__main__":
    unittest.main()
