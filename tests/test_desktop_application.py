"""Integration checks for the desktop command surface in disposable workspaces."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lindy_assistant.desktop.application import agent_call, dispatch
from lindy_assistant.desktop.workspace import RequestError, resolve


class DesktopTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.home = self.root / "Desktop Home"
        self.note = self.root / "Garden" / "pages" / "Water.md"
        self.archive = self.root / "Private Archive.zip"

    def call(self, action, workspace="personal", *, selected=None, graph=None, **args):
        packet = {"action": action, "workspace": workspace, "args": args}
        return dispatch(self.home, packet, selected=selected, graph=graph)

    def agent(self, tool, **args):
        return agent_call(self.home, "personal", tool, args, "MCP · Recorder")

    def connect(self):
        self.note.parent.mkdir(parents=True)
        self.note.write_bytes(b"- Check moisture before watering.\n")
        return self.call("connect", selected=self.note.parents[1], name="Garden")["workspace"]

    def scope(self, workspace, scope):
        current = self.call("sources", workspace)
        result = self.call("permissions", workspace, hash=current["hash"],
                           changes=[{"page": "Water", "scope": scope}])
        self.assertTrue(result["saved"])
        self.assertFalse(result["rescan"])

    def test_replaced_graph_blocks_agent_and_source_access_but_not_revocation(self):
        from lindy_assistant.desktop.agents import Credential
        key = self.connect()
        self.scope(key, "core")
        page = self.call("readPage", key, page="Water")
        kid = self.call("create", key, title="Irrigation", topic="Garden", content="Inspect soil",
                        source="Water", fingerprint=page["fingerprint"])["id"]
        grant = self.call("issue", key, name="Reviewer", scopes=["read", "evidence"])
        credential = Credential.parse(self.home, grant["token"])
        reviewed = credential.authorize()
        moved = self.root / "Moved"
        self.note.parents[1].rename(moved)
        self.assertFalse(self.call("refresh", key)["connected"])
        self.note.parent.mkdir(parents=True)
        self.note.write_text("A different notebook", encoding="utf-8")
        (self.note.parents[1] / ".lindy_graph_id").write_text("new_graph", encoding="utf-8")
        self.assertFalse(self.call("refresh", key)["connected"])
        for action, args in [("sources", {}), ("scan", {}), ("readPage", {"page": "Water"}),
                             ("evidence", {"id": kid})]:
            with self.subTest(action=action), self.assertRaisesRegex(RequestError, "graph_unavailable"):
                self.call(action, key, **args)
        with self.assertRaises(RequestError):
            credential.finish(reviewed, "memory_evidence", True)
        with self.assertRaises(RequestError):
            credential.authorize()
        with self.assertRaisesRegex(RequestError, "graph_identity_mismatch"):
            self.call("reconnect", key, selected=self.note.parents[1])
        self.assertEqual(self.call("agents", key)["agents"][0]["id"], grant["id"])
        self.assertTrue(self.call("revoke", key, id=grant["id"])["revoked"])
        self.note.parents[1].rename(self.root / "Different")
        self.assertTrue(self.call("reconnect", key, selected=moved)["connected"])
        self.assertEqual(self.call("evidence", key, id=kid)["body"], page["body"])
        with self.assertRaises(RequestError):
            credential.authorize()

    def test_explicit_switch_repairs_malformed_selection_without_reseeding(self):
        self.call("start")
        (self.home / "active.json").write_text("{", encoding="utf-8")
        with self.assertRaisesRegex(RequestError, "selection_unreadable"):
            self.call("start")
        self.call("switch", key="personal")
        self.assertEqual(self.call("start")["workspace"], "personal")
        demo = resolve(self.home, "demo")
        state = self.call("sources", "demo")
        name = state["pages"][0]["page"]
        self.call("permissions", "demo", hash=state["hash"], changes=[{"page":name,"scope":"catalog_only"}])
        (demo.paths.data_root.parent / "library.json").rename(self.root / "saved.json")
        with self.assertRaisesRegex(RequestError, "library_metadata_missing"):
            self.call("switch", key="demo")
        self.assertNotIn(name, demo.rules.core_pages)
        self.assertEqual(self.call("start")["workspace"], "personal")

    def test_detached_restore_after_withdrawing_all_page_grants(self):
        key = self.connect()
        self.scope(key, "core")
        page = self.call("readPage", key, page="Water")
        self.call("create",key,title="From notebook",topic="Garden",content="Check moisture",
                  source="Water",fingerprint=page["fingerprint"])
        self.call("create",key,title="Personal",topic="Garden",content="Visit greenhouse")
        self.scope(key, "catalog_only")
        self.call("export", key, selected=self.archive)
        data = self.call("restore", selected=self.archive, name="Detached")
        self.assertEqual([item["title"] for item in data["items"]], ["Personal"])
        self.assertEqual(self.call("sources", data["workspace"])["pages"], [])

    def test_exclusion_before_registration_covers_nfc_and_decomposed_filenames(self):
        from lindy_assistant.graphs import load_registry, list_graphs
        self.note.parent.mkdir(parents=True)
        self.note.write_text("Summary\nSee [[Cafe\u0301]]\nSee [[Caf%C3%A9]]\n", encoding="utf-8")
        (self.note.parent / "Cafe\u0301.md").write_text("fixture", encoding="utf-8")
        key = self.call("connect", selected=self.note.parents[1], name="Notes", exclusions=["Café"])["workspace"]
        lib = resolve(self.home, key)
        self.assertEqual(load_registry(lib.paths)["graphs"][0]["signature"]["page_count"], 1)
        self.assertIsNone(list_graphs(lib.paths)[0]["page_count"])
        self.assertEqual([r["page"] for r in self.call("sources", key)["pages"]], ["Water"])
        self.scope(key, "reference")
        page = self.call("readPage", key, page="Water")
        self.assertIn("Summary", page["body"])
        self.assertNotIn("Caf", page["body"])
        self.assertNotIn("fixture", page["body"])
        self.assertNotIn("Caf", json.dumps(self.call("sources", key), ensure_ascii=False))

    def test_first_run_and_switch_preserve_separate_workspaces(self):
        demo = self.call("start")
        self.assertEqual(demo["workspace"], "demo")
        self.assertEqual({item["status"] for item in demo["items"]}, {"active", "candidate"})
        first = demo["items"][0]
        self.assertIn(first["title"], self.call("evidence", "demo", id=first["id"])["body"])
        self.assertEqual(self.call("switch", key="personal")["items"], [])
        self.assertEqual(self.call("start")["workspace"], "personal")
        with self.assertRaisesRegex(RequestError, "knowledge_not_accessible"):
            self.call("get", id=first["id"])
        created = self.call("newLibrary", name="植物")
        self.assertNotIn(created["workspace"], {"personal", "demo"})
        self.call("rename", created["workspace"], name="种植实验")
        names = {row["key"]: row["name"] for row in self.call("libraries")["libraries"]}
        self.assertEqual(names[created["workspace"]], "种植实验")
        self.assertEqual(self.call("switch", key="demo")["items"], demo["items"])

    def test_edit_correct_and_retract_require_the_displayed_version(self):
        self.call("switch", key="personal")
        kid = self.call("create", title="照明", topic="摄影", content="逆光")["id"]
        self.assertEqual(self.call("search", query="逆光")["items"][0]["id"], kid)
        for invalid in (None, False, "1", -1):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(RequestError, "invalid_revision"):
                self.call("edit", id=kid, revision=invalid, content="改动")
        with self.assertRaisesRegex(RequestError, "invalid_id"):
            self.call("edit", id=kid[:8], revision=1, content="改动")
        self.call("edit", id=kid, revision=1, content="侧光")
        for action in ("edit", "correct", "retract"):
            with self.subTest(action=action), self.assertRaisesRegex(RequestError, "revision_conflict"):
                self.call(action, id=kid, revision=1, content="过时的改动")
        corrected = self.call("correct", id=kid, revision=2, title="补光", content="漫反射")["id"]
        self.assertNotEqual(kid, corrected)
        self.assertEqual([item["id"] for item in self.call("refresh")["items"]], [corrected])
        self.call("edit", id=corrected, revision=1, content="窗边漫反射")
        detail = self.call("get", id=corrected)
        self.assertEqual(detail["kind"], "manual_correction")
        self.assertEqual(detail["previous"]["content"], "侧光")
        self.assertEqual(detail["content"], "窗边漫反射")
        self.assertEqual(detail["revision"], 2)
        self.call("retract", id=corrected, revision=2)
        self.assertEqual(self.call("search")["items"], [])
        with self.assertRaisesRegex(RequestError, "knowledge_not_accessible"):
            self.call("get", id=corrected)

    def test_agent_proposals_are_private_until_explicitly_approved(self):
        self.call("switch", key="personal")
        kid = self.agent("memory_propose", title="Mint", topic="Garden", content="Prune tips")["id"]
        self.call("edit", id=kid, revision=1, content="Pinch tips")
        self.assertEqual(self.call("get", id=kid)["status"], "candidate")
        self.assertEqual(self.agent("memory_search")["items"], [])
        with self.assertRaisesRegex(RequestError, "knowledge_not_accessible"):
            self.agent("memory_get", id=kid)
        with self.assertRaisesRegex(RequestError, "candidate_only"):
            self.call("correct", id=kid, revision=2, content="Changed")
        with self.assertRaisesRegex(RequestError, "revision_conflict"):
            self.call("approve", id=kid, revision=1)
        self.call("approve", id=kid, revision=2, kind="case")
        detail = self.agent("memory_get", id=kid)
        self.assertEqual(detail["status"], "active")
        self.assertEqual(detail["kind"], "case")
        self.assertEqual(detail["content"], "Pinch tips")
        self.assertEqual(detail["basis"], "dialogue_user_approved")
        self.assertIn("Recorder", detail["author"])
        second = self.agent("memory_propose", title="Basil", topic="Garden", content="Water daily")["id"]
        self.call("reject", id=second, revision=1)
        self.assertEqual([m["id"] for m in self.call("search")["items"]], [kid])

    def test_option_like_text_round_trips_without_becoming_flags(self):
        self.call("switch", key="personal")
        fields = {"title": "--title", "topic": "Notes", "content": "- first\n- second",
                  "conditions": ["--json", "-1 °C"], "exceptions": ["--user-approved"]}
        kid = self.agent("memory_propose", **fields)["id"]
        saved = self.call("get", id=kid)
        self.assertEqual(saved["status"], "candidate")
        self.assertEqual({field: saved[field] for field in fields}, fields)

    def test_untrusted_parameters_do_not_grant_access(self):
        self.call("switch", key="personal")
        with self.assertRaisesRegex(RequestError, "unknown_action"):
            self.call("rules-set")
        with self.assertRaisesRegex(RequestError, "unknown_workspace"):
            self.call("refresh", "../personal")
        with self.assertRaisesRegex(RequestError, "selection_required"):
            self.call("connect", name="Unexpected", path=str(self.root))
        fields = dict(title="Plant", topic="Garden", content="Observe")
        for source in (False, [], 7):
            with self.subTest(source=source), self.assertRaises(RequestError):
                self.call("create", source=source, **fields)
        with self.assertRaises(RequestError):
            self.agent("memory_propose", kind="user_principle", **fields)
        with self.assertRaises(RequestError):
            self.agent("approve", **fields)
        self.assertEqual(self.call("refresh")["items"], [])

    def test_source_grants_and_revocation_leave_original_untouched(self):
        key = self.connect()
        original = self.note.read_bytes()
        initial = self.call("sources", key)
        self.assertEqual(initial["pages"], [{"page": "Water", "scope": "catalog_only"}])
        with self.assertRaisesRegex(RequestError, "source_unavailable"):
            self.call("readPage", key, page="Water")
        self.scope(key, "reference")
        page = self.call("readPage", key, page="Water")
        self.assertIn("moisture", page["body"])
        fields = dict(title="Plants", topic="Garden", source="Water", content="Check soil",
                      fingerprint=page["fingerprint"])
        with self.assertRaisesRegex(RequestError, "source_unavailable"):
            self.call("create", key, **fields)
        with self.assertRaisesRegex(RequestError, "rules_conflict"):
            self.call("permissions", key, hash=initial["hash"], changes=[{"page": "Water", "scope": "core"}])
        self.scope(key, "core")
        kid = self.call("create", key, **fields)["id"]
        self.assertEqual(self.call("evidence", key, id=kid)["body"], page["body"])
        with self.assertRaisesRegex(RequestError, "source_unavailable"):
            self.call("evidence", key, id=kid, index=-1)
        new = self.call("correct", key, id=kid, revision=1, content="Check drainage")["id"]
        corrected = self.call("get", key, id=new)
        self.assertEqual(corrected["previous"]["content"], fields["content"])
        self.assertEqual(corrected["basis"], "primary_only")
        self.scope(key, "catalog_only")
        self.assertEqual(self.call("refresh", key)["items"], [])
        for action in ("get", "evidence"):
            with self.subTest(action=action), self.assertRaisesRegex(RequestError, "knowledge_not_accessible"):
                self.call(action, key, id=new)
        self.scope(key, "core")
        self.assertEqual(self.call("search", key)["items"], [])
        self.assertEqual(self.note.read_bytes(), original)
        self.assertEqual(set(self.note.parents[1].rglob("*")), {self.note.parent, self.note})

    def test_out_of_band_exclusion_wins_over_a_cached_desktop_grant(self):
        key = self.connect()
        self.scope(key, "core")
        cached = self.call("sources", key)
        page = self.call("readPage", key, page="Water")
        kid = self.call("create", key, title="Irrigation", topic="Garden", content="Inspect soil",
                        source="Water", fingerprint=page["fingerprint"])["id"]
        policy = self.root / "scope.json"
        policy.write_text('{"exclude_pages":["Water"],"core_pages":["Water"]}', encoding="utf-8")
        resolve(self.home, key).command("rules-set", "--rules", str(policy))
        after = self.call("sources", key)
        self.assertEqual(after["pages"], [])
        self.assertEqual(self.call("search", key, query="Irrigation")["items"], [])
        with self.assertRaisesRegex(RequestError, "knowledge_not_accessible"):
            self.call("evidence", key, id=kid)
        with self.assertRaisesRegex(RequestError, "source_unavailable"):
            self.call("readPage", key, page="Water")
        for saved, reason in ((cached, "rules_conflict"), (after, "invalid_changes")):
            with self.subTest(reason=reason), self.assertRaisesRegex(RequestError, reason):
                self.call("permissions", key, hash=saved["hash"], changes=[{"page": "Water", "scope": "core"}])
        self.assertEqual(self.call("sources", key)["pages"], [])

    def test_changed_evidence_is_distinguishable_from_the_original(self):
        key = self.connect()
        self.scope(key, "core")
        page = self.call("readPage", key, page="Water")
        fields = dict(title="Watering", topic="Garden", content="Moisture", source="Water",
                      fingerprint=page["fingerprint"])
        kid = self.call("create", key, **fields)["id"]
        self.assertIs(self.call("evidence", key, id=kid)["changed"], False)
        self.note.write_bytes(b"- New observation.\n")
        evidence = self.call("evidence", key, id=kid)
        self.assertIs(evidence["changed"], True)
        self.assertIn("New observation", evidence["body"])
        with self.assertRaisesRegex(RequestError, "source_changed"):
            self.call("create", key, **fields)
        with self.assertRaisesRegex(RequestError, "source_changed"):
            self.call("edit", key, id=kid, revision=1, content="Changed")
        self.call("scan", key)
        self.assertEqual(self.call("refresh", key)["items"], [])

    def test_private_bridge_frames_are_isolated_and_recover_from_errors(self):
        packets = [b"invalid", b"[]"]
        for action, args in [("switch", {"key": "personal"}), ("readPage", {"page": "missing"}),
                             ("create", {"title": "种子", "topic": "花园", "content": "第一行\n第二行"}),
                             ("search", {"query": "种子"})]:
            request = {"action": action, "workspace": "personal", "args": args}
            packets.append(json.dumps({"request": request}).encode("ascii"))
        proc = subprocess.run(
            [sys.executable, "-I", "-B", "-S", ROOT / "desktop/bridge.py", "--serve"],
            cwd=self.root, env=dict(os.environ, LINDY_DESKTOP_HOME=str(self.home)),
            input=b"\n".join(packets) + b"\n", capture_output=True, check=True, timeout=30,
        )
        frames = [json.loads(line) for line in proc.stdout.splitlines()]
        self.assertEqual([f["ok"] for f in frames], [False, False, True, False, True, True])
        self.assertEqual(frames[3]["error"], "source_unavailable")
        self.assertEqual(frames[5]["value"]["items"][0]["preview"], "第一行\n第二行")
        self.assertNotIn(str(self.root), str(frames))
        self.assertEqual(frames[5]["value"], self.call("search", query="种子"))

    def test_dialogue_backup_restores_into_separate_workspace(self):
        self.call("switch", key="personal")
        kid = self.call("create", title="Mint", topic="Garden", content="Pinch tips")["id"]
        self.call("export", selected=self.archive)
        self.assertTrue(self.call("verify", selected=self.archive)["files"])
        restored = self.call("restore", selected=self.archive, name="Recovered")
        copy = restored["workspace"]
        self.assertNotEqual(copy, "personal")
        self.assertEqual(restored["items"][0]["id"], kid)
        self.call("edit", copy, id=kid, revision=1, content="Changed")
        self.assertEqual(self.call("get", id=kid)["content"], "Pinch tips")
        self.assertEqual(self.call("get", copy, id=kid)["content"], "Changed")
        before = self.call("libraries")
        self.archive.write_bytes(b"invalid")
        for action in ("verify", "restore"):
            with self.subTest(action=action), self.assertRaisesRegex(RequestError, "invalid_archive"):
                self.call(action, selected=self.archive, name="Broken")
        self.assertEqual(self.call("libraries"), before)
        self.assertEqual(self.call("start")["workspace"], copy)

    def test_note_backup_needs_verified_binding_and_cannot_write_to_vault(self):
        key = self.connect()
        self.scope(key, "core")
        page = self.call("readPage", key, page="Water")
        kid = self.call("create", key, title="Plants", topic="Garden", source="Water", content="Check soil",
                        fingerprint=page["fingerprint"])["id"]
        with self.assertRaisesRegex(RequestError, "unsafe_destination"):
            self.call("export", key, selected=self.note.with_suffix(".zip"))
        self.call("export", key, selected=self.archive)
        self.assertFalse(self.note.with_suffix(".zip").exists())
        other = self.root / "Different" / "pages"
        other.mkdir(parents=True)
        (other / "Water.md").write_bytes(b"- Unrelated journal.\n")
        with self.assertRaisesRegex(RequestError, "original_graph_required"):
            self.call("restore", key, selected=self.archive, name="No vault")
        with self.assertRaisesRegex(RequestError, "graph_identity_mismatch"):
            self.call("restore", key, selected=self.archive, graph=other.parent, name="Wrong vault")
        self.assertEqual(self.call("start")["workspace"], key)
        recovered = self.call("restore", key, selected=self.archive, graph=self.note.parents[1], name="Backup")
        self.assertNotEqual(recovered["workspace"], key)
        self.assertEqual(self.call("evidence", recovered["workspace"], id=kid)["body"], page["body"])

    def test_catalog_only_backup_recovers_dialogue_without_binding_a_folder(self):
        key = self.connect()
        kid = self.call("create", key, title="Weather", topic="Garden", content="Clouds")["id"]
        self.call("export", key, selected=self.archive)
        with self.assertRaisesRegex(RequestError, "graph_identity_mismatch"):
            self.call("restore", key, selected=self.archive, graph=self.note.parents[1], name="Unverified")
        restored = self.call("restore", key, selected=self.archive, name="Detached")
        copy = restored["workspace"]
        self.assertEqual(self.call("get", copy, id=kid)["content"], "Clouds")
        self.assertEqual(self.call("sources", copy)["pages"], [])
        self.assertEqual(self.call("sources", key)["pages"], [{"page": "Water", "scope": "catalog_only"}])


if __name__ == "__main__":
    unittest.main()
