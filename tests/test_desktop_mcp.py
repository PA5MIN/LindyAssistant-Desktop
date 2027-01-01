"""Real local stdio flows, including changes made while the client stays connected."""
from __future__ import annotations

import io
import json
import os
import queue
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lindy_assistant.desktop import agents, application, mcp, memory, workspace


class Client:
    def __init__(self, home: Path, token: str):
        env = {**os.environ, "LINDY_DESKTOP_TOKEN": token, "LINDY_DESKTOP_HOME": str(home)}
        self.proc = subprocess.Popen(
            [sys.executable, "-I", "-B", "-S", "-u", ROOT / "desktop" / "bridge.py", "--mcp"],
            cwd=ROOT, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        self.next_id = 0
        self.lines = queue.Queue()
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()

    def _read(self):
        for line in self.proc.stdout:
            self.lines.put(line)

    def close(self):
        self.proc.stdin.close()
        try:
            self.proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
            raise
        finally:
            self.reader.join(timeout=3)
            self.proc.stdout.close()
            err = self.proc.stderr.read()
            self.proc.stderr.close()
        if self.proc.returncode or err or not self.lines.empty():
            raise AssertionError("Server exited with errors or wrote unexpected output")

    def send(self, data):
        line = data if isinstance(data, bytes) else json.dumps(data).encode()
        self.proc.stdin.write(line + b"\n")
        self.proc.stdin.flush()

    def receive(self):
        return json.loads(self.lines.get(timeout=15))

    def rpc(self, method, **params):
        self.next_id += 1
        self.send({"jsonrpc": "2.0", "method": method, "params": params, "id": self.next_id})
        response = self.receive()
        if response.get("id") != self.next_id or response.get("jsonrpc") != "2.0":
            raise AssertionError("Mismatched JSON-RPC envelope")
        return response

    def initialize(self):
        hello = self.rpc("initialize", protocolVersion="2025-11-25", capabilities={},
                         clientInfo={"name": "local-test", "version": "1.0"})
        self.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        return hello

    def tool(self, name, **kwargs):
        return self.rpc("tools/call", name=name, arguments=kwargs)

    def result(self, name, **kwargs):
        reply = self.tool(name, **kwargs)["result"]
        if reply["isError"]:
            raise AssertionError(reply["structuredContent"])
        if json.loads(reply["content"][0]["text"]) != reply["structuredContent"]:
            raise AssertionError("Text and structured content disagree")
        return reply["structuredContent"]


class LocalMCP(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="lindy local stdio ")
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.lib = workspace.select(self.home)

    def connect(self, *scopes, initialize=True):
        self.grant = agents.issue(self.home, self.lib.key, "本地助手", list(scopes))
        client = Client(self.home, self.grant["token"])
        self.addCleanup(client.close)
        if initialize:
            self.assertEqual(client.initialize()["result"]["protocolVersion"], "2025-11-25")
        return client

    def test_readonly_default_and_revocation_on_open_session(self):
        client = self.connect()
        self.assertEqual(client.rpc("ping")["result"], {})
        tools = client.rpc("tools/list")["result"]["tools"]
        self.assertEqual([t["name"] for t in tools], ["memory_search", "memory_get", "memory_related"])
        self.assertTrue(all(t["annotations"]["readOnlyHint"] for t in tools))
        card = client.result("memory_search", limit=1)["items"][0]
        self.assertEqual(client.result("memory_get", id=card["id"])["status"], "active")
        self.assertTrue(client.result("memory_related", id=card["id"])["items"])
        for name in ("memory_evidence", "memory_propose", "task_resume", "task_checkpoint", "rules_set"):
            self.assertEqual(client.tool(name)["error"]["code"], -32602)
        ledger = workspace.directory(self.home, self.lib.key) / "agents.json"
        if os.name == "posix":
            self.assertEqual(ledger.stat().st_mode & 0o777, 0o600)
        self.assertNotIn(self.grant["token"], ledger.read_text(encoding="utf-8"))
        self.assertNotIn(card["title"], ledger.read_text(encoding="utf-8"))
        self.assertNotIn(card["id"], ledger.read_text(encoding="utf-8"))
        data = agents.list_agents(self.home, self.lib.key)
        self.assertTrue(data["agents"][0]["lastUsed"])
        self.assertNotIn("token", data["agents"][0])
        self.assertNotIn("digest", data["agents"][0])
        self.assertEqual(set(data["activity"][0]), {"name", "tool", "ok", "time"})
        agents.revoke(self.home, self.lib.key, self.grant["id"])
        self.assertEqual(client.rpc("tools/list")["error"]["code"], -33000)
        self.assertEqual(client.tool("memory_get", id=card["id"])["error"]["code"], -33000)
        self.assertEqual(agents.list_agents(self.home, self.lib.key)["agents"], [])

    def test_only_candidates_and_shared_checkpoint_revisions(self):
        client = self.connect("propose", "tasks")
        inputs = {"title": "Visible after approval", "topic": "Rules", "content": "A synthetic private thought.",
                  "conditions": ["Before dawn"], "exceptions": ["After noon"]}
        for extra in ({"kind": "experience"}, {"user_approved": True}, {"source": "surprise"},
                      {"workspace": "personal"}, {"conditions": ["x", None]}):
            self.assertTrue(client.tool("memory_propose", **{**inputs, **extra})["result"]["isError"])
        proposal = client.result("memory_propose", **inputs)
        self.assertEqual(proposal["status"], "candidate")
        kid = proposal["id"]
        self.assertTrue(client.tool("memory_get", id=kid)["result"]["isError"])
        self.assertNotIn(kid, [c["id"] for c in client.result("memory_search", limit=50)["items"]])
        draft = memory.detail(self.lib, kid, candidates=True)
        self.assertEqual(draft["author"], "MCP · 本地助手")
        memory.save(self.lib, "approve", {"id": kid, "revision": draft["revision"]})
        self.assertEqual(client.result("memory_get", id=kid)["conditions"], inputs["conditions"])
        first = client.result("task_checkpoint", task_id="demo.note", goal="A goal", next_step="Synthetic step")
        self.assertEqual(first["revision"], 1)
        self.assertTrue(client.tool("task_checkpoint", task_id="demo.note", goal="No revision")["result"]["isError"])
        latest = client.result("task_checkpoint", task_id="demo.note", goal="Updated", revision=1)
        self.assertEqual(latest["revision"], 2)
        self.assertTrue(client.tool("task_checkpoint", task_id="demo.note", goal="Stale", revision=1)["result"]["isError"])
        self.assertEqual(client.result("task_resume")["tasks"][0]["goal"], "Updated")
        self.assertNotIn(inputs["content"], json.dumps(agents.list_agents(self.home, self.lib.key)))

    def test_evidence_obeys_live_rules_and_cannot_select_an_arbitrary_page(self):
        client = self.connect("evidence")
        card = client.result("memory_search", limit=1)["items"][0]
        kid = card["id"]
        source = client.result("memory_evidence", id=kid)
        self.assertIn(card["title"], source["body"])
        for args in ({"page": "unrelated"}, {"index": -1}, {"index": True}, {"index": 99}):
            self.assertTrue(client.tool("memory_evidence", id=kid, **args)["result"]["isError"])
        rules = self.home / "empty.json"
        rules.write_text('{"core_pages":[]}', encoding="utf-8")
        self.lib.command("rules-set", "--rules=" + str(rules))
        denied = client.tool("memory_evidence", id=kid)
        self.assertTrue(denied["result"]["isError"])
        self.assertNotIn(card["source"], json.dumps(denied, ensure_ascii=False))
        self.assertEqual(client.result("memory_search")["items"], [])

    def test_own_credential_is_never_echoed_or_saved_as_a_memory_or_task(self):
        client = self.connect("tasks", "propose")
        token = self.grant["token"]
        draft = {"title": "App config", "topic": "Setup", "content": "Text"}
        for field in ("content", "conditions"):
            draft_value = f"My copied credential is {token}" if field == "content" else [token]
            failed = client.tool("memory_propose", **{**draft, field: draft_value})
            self.assertTrue(failed["result"]["isError"])
            self.assertEqual(failed["result"]["structuredContent"]["error"], "dialogue_contains_secret_like_content")
            self.assertFalse(token in json.dumps(failed))
        task = client.tool("task_checkpoint", task_id="sensitive", goal="Setup", next_step=token)
        self.assertTrue(task["result"]["isError"])
        self.assertFalse(token in json.dumps(task))
        self.assertEqual(client.result("task_resume")["tasks"], [])
        self.assertFalse(any(item["title"] == draft["title"]
                             for item in memory.search(self.lib, candidates=True)["items"]))
        self.assertFalse(token in json.dumps(agents.list_agents(self.home, self.lib.key)))

    def _while_read_pending(self, change_access):
        grant = agents.issue(self.home, self.lib.key, "Reader", ["propose"])
        completed = threading.Event()
        release = threading.Event()
        call = application.agent_call

        def delayed_call(*args):
            result = call(*args)
            completed.set()
            release.wait(10)
            return result

        def frames():
            yield {"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25"}}
            yield {"method": "notifications/initialized"}
            yield {"id": 2, "method": "tools/call", "params": {"name": "memory_search"}}
            self.assertTrue(completed.wait(5))
            yield {"id": 3, "method": "tools/call", "params": {"name": "memory_propose", "arguments": {
                "title": "Cancelled", "content": "Cancelled", "topic": "Never save this",
            }}}
            yield {"method": "notifications/cancelled", "params": {"requestId": 3}}
            change_access(grant)
            release.set()
            yield {"id": 4, "method": "tools/list"}

        lines = (json.dumps({"jsonrpc": "2.0", **frame}).encode() + b"\n" for frame in frames())
        stdin = SimpleNamespace(buffer=SimpleNamespace(readline=lambda n: next(lines, b"")))
        stdout = SimpleNamespace(buffer=io.BytesIO())
        with patch.dict(os.environ, {"LINDY_DESKTOP_TOKEN": grant["token"]}), \
                patch.object(application, "agent_call", delayed_call), \
                patch.object(sys, "stdin", stdin), patch.object(sys, "stdout", stdout):
            self.assertEqual(mcp.serve(self.home), 0)
        responses = [json.loads(line) for line in stdout.buffer.getvalue().splitlines()]
        self.assertEqual([r["id"] for r in responses], [1, 2, 4])
        self.assertEqual(responses[1]["error"]["code"], -33000)
        self.assertFalse(any(item["title"] == "Cancelled"
                             for item in memory.search(self.lib, candidates=True)["items"]))
        return responses[2]

    def test_cancel_queued_write_and_suppress_a_read_revoked_before_its_result(self):
        after = self._while_read_pending(lambda grant: agents.revoke(self.home, self.lib.key, grant["id"]))
        self.assertEqual(after["error"]["code"], -33000)

    def test_rule_change_in_flight_withholds_data_without_permanently_disabling_grant(self):
        def restrict(_):
            rules = self.home / "restricted.json"
            rules.write_text('{"core_pages":[]}', encoding="utf-8")
            self.lib.command("rules-set", "--rules=" + str(rules))

        after = self._while_read_pending(restrict)
        self.assertTrue(after["result"]["tools"])

    def test_token_cannot_follow_workspace_switch_or_instance_replacement(self):
        client = self.connect()
        private = workspace.select(self.home, "personal")
        private_id = memory.save(private, "create", dict(title="Private", topic="Hidden", content="Local"))["id"]
        self.assertTrue(client.tool("memory_get", id=private_id)["result"]["isError"])
        self.assertTrue(client.result("memory_search")["items"])
        folder = workspace.directory(self.home, self.lib.key)
        meta = json.loads((folder / "library.json").read_text(encoding="utf-8"))
        meta["instance"] = "new-test-instance"
        (folder / "library.json").write_text(json.dumps(meta), encoding="utf-8")
        (self.lib.paths.data_root / "instance.json").write_text(json.dumps({"instance_id": meta["instance"]}))
        self.assertEqual(client.rpc("tools/list")["error"]["code"], -33000)
        self.assertEqual(agents.list_agents(self.home, self.lib.key)["agents"], [])

    def test_bounded_framing_notifications_and_input_checks(self):
        client = self.connect(initialize=False)
        self.assertIn("error", client.rpc("tools/list"))
        client.initialize()
        for frame, expected in ((b"{", -32700), (b"\xff", -32700), ([], -32600),
                                (b"x" * 550_000, -32600), (b'{"method": NaN}', -32700)):
            client.send(frame)
            self.assertEqual(client.receive()["error"]["code"], expected)
        for method in ("notifications/cancelled", "tools/call", "unknown"):
            client.send({"jsonrpc": "2.0", "method": method, "params": {"requestId": 77}})
        for args in ({"limit": True}, {"limit": 0}, {"limit": 51}, {"limit": 1.5},
                     {"query": "xx\u0000xx"}, {"query": "x" * 513}, {"path": "forbidden"}):
            self.assertTrue(client.tool("memory_search", **args)["result"]["isError"])
        self.assertTrue(client.tool("memory_get", id="abc123")["result"]["isError"])
        self.assertEqual(client.rpc("arbitrary/shell")["error"]["code"], -32601)
        self.assertEqual(client.rpc("ping")["result"], {})

    def test_modern_discovery_and_per_request_versioning(self):
        client = self.connect(initialize=False)
        fields = {"io.modelcontextprotocol/protocolVersion": "2026-07-28",
                  "io.modelcontextprotocol/clientCapabilities": {}}
        info = client.rpc("server/discover", _meta=fields)["result"]
        self.assertEqual(info["resultType"], "complete")
        self.assertIn("2026-07-28", info["supportedVersions"])
        self.assertIn("tools", info["capabilities"])
        listing = client.rpc("tools/list", _meta=fields)["result"]
        self.assertEqual(len(listing["tools"]), 3)
        for response in (info, listing):
            self.assertEqual(response["cacheScope"], "private")
            self.assertEqual(response["ttlMs"], 0)
        self.assertEqual(client.rpc("tools/list")["error"]["code"], -32602)
        fields["io.modelcontextprotocol/protocolVersion"] = "1900-01-01"
        self.assertEqual(client.rpc("server/discover", _meta=fields)["error"]["code"], -32022)

    def test_invalid_credentials_fail_closed_without_initializing(self):
        missing = self.home / "absent"
        for token in ("", "invalid", "lindy_mcp_demo." + "1" * 32 + "." + "2" * 43):
            client = Client(missing, token)
            self.addCleanup(client.close)
            self.assertEqual(client.initialize()["error"]["code"], -33000)
            self.assertEqual(client.rpc("tools/list")["error"]["code"], -33000)
        self.assertFalse(missing.exists())


if __name__ == "__main__":
    unittest.main()
