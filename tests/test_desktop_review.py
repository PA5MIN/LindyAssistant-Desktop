"""Review changed evidence in disposable desktop libraries."""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lindy_assistant.desktop import memory, review
from lindy_assistant.desktop.application import agent_call, dispatch
from lindy_assistant.desktop.workspace import RequestError, create
from lindy_assistant.knowledge import KnowledgeItem, ingest_l2_item
from lindy_assistant.permissions import publish_rules
from lindy_assistant.scope import ScopeRules, save_persisted_rules
from lindy_assistant.store import open_store


class ReviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        pages = root / "Garden" / "pages"
        pages.mkdir(parents=True)
        self.water = pages / "Water.md"
        self.pot = pages / "Pot.md"
        self.water.write_text("- Water the soil.\n", encoding="utf-8")
        self.pot.write_text("- Use a pot with a hole.\n", encoding="utf-8")
        self.lib = create(root / "home", "Garden", graph=pages.parent)
        publish_rules(self.lib.paths, self.lib.gid, ScopeRules(core_pages=["Water", "Pot"]))
        self.lib.command("scan")

    def remember(self):
        note = memory.read_page(self.lib, "Water")
        return memory.save(self.lib, "create", {
            "content": "Water regularly.", "title": "Routine", "topic": "Garden",
            "source": "Water", "fingerprint": note["fingerprint"],
            "conditions": ["Dry topsoil"], "exceptions": ["During dormancy"],
        })["id"]

    def change(self, note="- Water in the morning.\n"):
        self.water.write_text(note, encoding="utf-8")
        self.lib.command("scan")

    def refresh(self, preview, **fields):
        return review.renew(self.lib, {
            "id": preview["id"], "revision": preview["revision"], "stamp": preview["stamp"],
            "content": "Water in the morning.", **fields,
        })

    def test_preview_is_read_only_and_renew_preserves_identity_and_metadata(self):
        kid = self.remember()
        self.assertEqual(review.waiting(self.lib), {"items": []})
        # Force Windows line endings on every host. Text previews normalize them,
        # but the source must remain byte-for-byte unchanged after renewal.
        self.water.write_bytes(b"- Water in the morning.\r\n")
        self.lib.command("scan")
        self.assertEqual(review.waiting(self.lib), {"items": [{
            "id": kid, "title": "Routine", "topic": "Garden", "source": "Water", "revision": 1,
        }]})
        self.assertEqual(memory.search(self.lib)["items"], [])
        old_text = self.water.read_bytes()
        preview = review.compare(self.lib, kid)
        self.assertEqual(preview, review.compare(self.lib, kid))
        self.assertEqual(preview["content"], "Water regularly.")
        self.assertEqual(preview["conditions"], ["Dry topsoil"])
        self.assertEqual(preview["exceptions"], ["During dormancy"])
        self.assertEqual(preview["sources"], [
            {"page": "Water", "role": "primary", "body": "- Water in the morning.\n", "truncated": False, "changed": True},
        ])
        self.assertTrue(preview["canRenew"])
        self.assertTrue(preview["stamp"])
        self.assertEqual(preview["reason"], "")
        self.assertEqual(self.refresh(preview), {"id": kid, "status": "active"})
        current = memory.detail(self.lib, kid)
        self.assertEqual((current["revision"], current["basis"]), (2, "primary_only"))
        self.assertEqual(current["content"], "Water in the morning.")
        for field in ("title", "topic", "kind", "conditions", "exceptions"):
            self.assertEqual(current[field], preview[field])
        self.assertFalse(memory.evidence(self.lib, kid)["changed"])
        self.assertEqual(review.waiting(self.lib), {"items": []})
        self.assertEqual(self.water.read_bytes(), old_text)
        with self.assertRaisesRegex(RequestError, "revision_conflict"):
            self.refresh(preview)
        with self.lib.reader() as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM knowledge_items").fetchone()[0], 1)

    def full(self, kind="experience", *, extra=False, block="", image=None):
        fp = self.lib.command("read", "--page=Water", "--read-only", "--reader=markdown")["fingerprint"]
        options = []
        if extra:
            evidence = [{"page": "Pot", "role": "condition",
                         "fp": memory.read_page(self.lib, "Pot")["fingerprint"]}]
            options = ["--evidence-json=" + json.dumps(evidence)]
        if image:
            options.append("--image-evidence-json=" + json.dumps([image]))
        return self.lib.command(
            "ingest", "--topic=Garden", "--title=Check", "--kind=" + kind, "--content=Water the soil.",
            "--source-page=Water", "--source-fp=" + fp, "--source-block-id=" + block, *options,
        )["result"]

    def test_full_single_source_uses_the_new_fingerprint(self):
        kid = self.full()
        self.change()
        def desktop(action, **args):
            return dispatch(self.lib.home, {"workspace": self.lib.key, "action": action, "args": args})

        self.assertEqual(desktop("waiting")["items"][0]["id"], kid)
        preview = desktop("compare", id=kid)
        result = desktop("renew", id=kid, revision=preview["revision"],
                         stamp=preview["stamp"], content="Water in the morning.")
        self.assertEqual(result, {"id": kid, "status": "active"})
        self.assertEqual(memory.detail(self.lib, kid)["basis"], "full")
        self.lib.command("scan")
        self.assertFalse(memory.evidence(self.lib, kid)["changed"])

    def test_candidate_and_supplemental_evidence_stay_intact(self):
        kid = self.full("candidate", extra=True)
        self.pot.write_text("- Add drainage holes.\n", encoding="utf-8")
        self.lib.command("scan")
        preview = review.compare(self.lib, kid)
        self.assertEqual([(s["page"], s["role"], s["changed"]) for s in preview["sources"]], [
            ("Water", "primary", False), ("Pot", "condition", True),
        ])
        self.assertEqual(self.refresh(preview), {"id": kid, "status": "candidate"})
        self.assertEqual(memory.search(self.lib)["items"], [])
        detail = memory.detail(self.lib, kid, candidates=True)
        self.assertEqual(detail["sources"][1]["role"], "condition")
        self.assertEqual(detail["kind"], "candidate")
        self.assertFalse(memory.evidence(self.lib, kid, 1, candidates=True)["changed"])

    def test_modified_disk_or_rescan_invalidates_the_preview(self):
        kid = self.remember()
        self.change()
        preview = review.compare(self.lib, kid)
        self.water.write_text("- Water after sunset.\n", encoding="utf-8")
        unsynced = review.compare(self.lib, kid)
        self.assertFalse(unsynced["canRenew"])
        self.assertEqual(unsynced["reason"], "source_changed")
        with self.assertRaisesRegex(RequestError, "source_changed"):
            self.refresh(preview)
        self.lib.command("scan")
        current = review.compare(self.lib, kid)
        self.assertNotEqual(current["stamp"], preview["stamp"])
        with self.assertRaisesRegex(RequestError, "source_changed"):
            self.refresh(preview)
        self.assertEqual(review.waiting(self.lib)["items"][0]["revision"], 1)

    def test_final_ingest_still_checks_the_disk_after_confirmation(self):
        kid = self.remember()
        self.change()
        preview = review.compare(self.lib, kid)
        command = type(self.lib).command

        def interleaved(lib, verb, *args):
            if verb == "ingest":
                self.water.write_text("- Water less.\n", encoding="utf-8")
            return command(lib, verb, *args)

        with patch.object(type(self.lib), "command", interleaved):
            with self.assertRaisesRegex(RequestError, "^source_changed$"):
                self.refresh(preview)
        self.assertEqual(review.waiting(self.lib)["items"][0]["revision"], 1)

    def test_revoked_supplemental_without_rescan_hides_the_whole_item(self):
        kid = self.full(extra=True)
        self.change()
        preview = review.compare(self.lib, kid)
        rules = ScopeRules(core_pages=["Water"], exclude_pages=["Pot"])
        save_persisted_rules(self.lib.paths.data_root, self.lib.gid, rules)
        with patch.object(memory, "read_page", side_effect=AssertionError("unexpected page access")):
            self.assertEqual(review.waiting(self.lib), {"items": []})
            with self.assertRaisesRegex(RequestError, "knowledge_not_accessible"):
                review.compare(self.lib, kid)
            with self.assertRaisesRegex(RequestError, "knowledge_not_accessible"):
                self.refresh(preview)

    def test_policy_change_during_preview_discards_the_result(self):
        kid = self.remember()
        self.change()
        read = memory.read_page

        def revoke_after_read(lib, page):
            result = read(lib, page)
            save_persisted_rules(lib.paths.data_root, lib.gid, ScopeRules(exclude_pages=["Water"]))
            return result

        with patch.object(memory, "read_page", revoke_after_read):
            with self.assertRaisesRegex(RequestError, "rules_conflict"):
                review.compare(self.lib, kid)
        self.assertEqual(review.waiting(self.lib)["items"], [])

    def test_new_embed_does_not_disclose_an_excluded_page_in_the_preview(self):
        kid = self.remember()
        self.change()
        save_persisted_rules(self.lib.paths.data_root, self.lib.gid,
                             ScopeRules(core_pages=["Water"], exclude_pages=["Pot"]))
        self.water.write_text("- {{embed [[Pot]]}}\n", encoding="utf-8")
        preview = review.compare(self.lib, kid)
        self.assertFalse(preview["canRenew"])
        self.assertNotIn("Pot", json.dumps(preview))

    def test_missing_truncated_and_embedded_content_block_confirmation(self):
        kid = self.remember()
        for raw, reason in [
            ("- " + "x" * memory.MAX_EVIDENCE, "source_too_large"),
            ("- {{embed [[Pot]]}}\n", "complex_evidence"),
            ("- ![pot](../assets/pot.png)\n", "complex_evidence"),
            (None, "source_unavailable"),
        ]:
            with self.subTest(reason=reason):
                if raw is None:
                    self.water.unlink()
                    self.lib.command("scan")
                else:
                    self.change(raw)
                preview = review.compare(self.lib, kid)
                self.assertFalse(preview["canRenew"])
                self.assertEqual(preview["reason"], reason)
                if raw is None:
                    self.assertIsNone(preview["sources"][0]["changed"])
                    self.assertEqual(preview["sources"][0]["body"], "")
                if reason == "source_too_large":
                    self.assertTrue(preview["sources"][0]["truncated"])
                with self.assertRaisesRegex(RequestError, reason):
                    self.refresh(preview)

    def test_block_bound_facts_cannot_be_converted_to_page_facts(self):
        block = "e6724d75-f253-4241-8fc4-bd923c43d96c"
        self.change(f"- Water.\n  id:: {block}\n")
        kid = self.full(block=block)
        self.change(f"- Water less.\n  id:: {block}\n")
        self.assertEqual(review.compare(self.lib, kid)["reason"], "complex_evidence")

    def test_image_evidence_from_a_separate_page_requires_manual_review(self):
        assets = self.pot.parents[1] / "assets"
        assets.mkdir()
        picture = assets / "pot.png"
        picture.write_bytes(b"\x89PNG\r\n\x1a\nfixture")
        self.pot.write_text("- ![pot](../assets/pot.png)\n", encoding="utf-8")
        self.lib.command("scan")
        kid = self.full(image={"page": "Pot", "path": "../assets/pot.png",
                               "sha256": hashlib.sha256(picture.read_bytes()).hexdigest()})
        self.change()
        preview = review.compare(self.lib, kid)
        self.assertEqual(preview["reason"], "complex_evidence")
        with self.assertRaisesRegex(RequestError, "complex_evidence"):
            self.refresh(preview)
        save_persisted_rules(self.lib.paths.data_root, self.lib.gid,
                             ScopeRules(core_pages=["Water"], reference_pages=["Pot"]))
        self.assertEqual(review.waiting(self.lib)["items"], [])

    def test_unapproved_inference_is_not_promoted_by_renewal(self):
        kid = self.full("ai_inference")
        self.change()
        result = self.refresh(review.compare(self.lib, kid))
        self.assertEqual(result["status"], "candidate")
        self.assertEqual(memory.detail(self.lib, kid, candidates=True)["kind"], "ai_inference")
        self.assertEqual(memory.search(self.lib)["items"], [])

    def _python_record(self, kind="experience", status="candidate", approved=False, notes=None):
        fp = memory.read_page(self.lib, "Water")["fingerprint"]
        item = KnowledgeItem("Garden", "Watering", "Weekly.", kind, self.lib.gid, "Water", fp,
                             status=status, unverified_notes=notes)
        with closing(open_store(self.lib.paths.state_db)) as conn:
            ok, kid = ingest_l2_item(conn, self.lib.paths.knowledge_dir, item, user_approved=approved,
                                     effective_rules=self.lib.rules)
        self.assertTrue(ok, kid)
        return kid

    def test_regular_kind_pending_survives_renewal_without_promotion(self):
        kid = self._python_record()
        self.change()
        self.change("- Water in the evening.\n")
        view = review.compare(self.lib, kid)
        self.assertEqual(view["partition"], "candidate")
        self.assertEqual(self.refresh(view)["status"], "candidate")
        self.assertEqual(memory.search(self.lib)["items"], [])
        detail = memory.detail(self.lib, kid, candidates=True)
        self.assertEqual((detail["kind"], detail["status"]), ("experience", "candidate"))
        memory.save(self.lib, "approve", {"id": kid, "revision": detail["revision"]})
        self.assertEqual(memory.detail(self.lib, kid)["status"], "active")

    def test_missing_exact_recovery_preserves_candidate_and_rejects_partial_approval_marker(self):
        ordinary = self._python_record()
        ai = self._python_record("ai_inference", notes=["unverified:approval:user_approved"])
        saved = self.water.read_bytes()
        self.water.unlink()
        self.lib.command("scan")
        self.water.write_bytes(saved)
        self.lib.command("scan")
        self.assertEqual(memory.search(self.lib)["items"], [])
        recovered = memory.search(self.lib, candidates=True)["items"]
        self.assertEqual({item["id"] for item in recovered}, {ordinary, ai})
        self.assertEqual({item["status"] for item in recovered}, {"candidate"})

    def test_approved_inference_keeps_its_confirmation_after_edit_and_renewal(self):
        kid = self._python_record("ai_inference", status="active", approved=True)
        memory.save(self.lib, "edit", {"id": kid, "revision": 1, "content": "Twice a week."})
        self.assertEqual(memory.detail(self.lib, kid)["revision"], 2)
        self.change()
        view = review.compare(self.lib, kid)
        self.assertEqual(view["partition"], "active")
        self.assertEqual(self.refresh(view)["status"], "active")
        self.assertEqual(memory.detail(self.lib, kid)["revision"], 3)

    def test_review_is_desktop_only_and_rejects_forged_requests(self):
        kid = self.remember()
        self.change()
        preview = review.compare(self.lib, kid)
        for method in ("waiting", "compare", "renew", "memory_get"):
            with self.subTest(method=method), self.assertRaises(RequestError):
                agent_call(self.lib.home, self.lib.key, method, {"id": kid}, "Helper")
        for override in ({"id": kid[:8]}, {"revision": False}, {"revision": 2}, {"stamp": "old"},
                         {"kind": "user_principle"}, {"content": ""}):
            with self.subTest(field=next(iter(override))), self.assertRaises(RequestError):
                self.refresh(preview, **override)
        self.assertEqual(review.compare(self.lib, kid), preview)


if __name__ == "__main__":
    unittest.main()
