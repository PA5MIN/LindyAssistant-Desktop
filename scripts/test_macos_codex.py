"""Optional Codex app-server integration test. No user config, IP network or model turn."""
from __future__ import annotations

import argparse
from itertools import count
import json
from pathlib import Path
import selectors
import shutil
import subprocess
import tempfile
import time

from test_macos_bundle import DEFAULT_APP, check_formats, run

NO_IP = '(version 1)(allow default)(deny network-outbound (remote ip "*:*"))(deny network-inbound (local ip "*:*"))'
SERVER = "lindy-test"


class Rejected(Exception):
    def __init__(self, method: str, code: int):
        self.code = code
        super().__init__(f"{method} failed with RPC error {code}")


class Client:
    def __init__(self, process: subprocess.Popen):
        self.process = process
        self.ids = count(1)

    def request(self, method: str, params: dict, *, notify=False):
        rid = next(self.ids)
        message = dict(method=method, params=params, jsonrpc="2.0")
        if not notify:
            message["id"] = rid
        self.process.stdin.write(json.dumps(message).encode("utf-8") + b"\n")
        self.process.stdin.flush()
        if notify:
            return
        deadline = time.monotonic() + 25
        with selectors.DefaultSelector() as sel:
            sel.register(self.process.stdout, selectors.EVENT_READ)
            while time.monotonic() < deadline:
                if not sel.select(0.5):
                    continue
                line = self.process.stdout.readline()
                if not line:
                    raise RuntimeError("App server closed during " + method)
                event = json.loads(line)
                if event.get("id") == rid and "method" not in event:
                    if "error" in event:
                        raise Rejected(method, event["error"]["code"])
                    return event["result"]
        raise TimeoutError(method)

    def open(self, root: Path):
        self.request("initialize", {"clientInfo": {"name": "lindy_tool_check", "version": "1.0.0"},
                                    "capabilities": {"experimentalApi": True}})
        self.request("initialized", {}, notify=True)
        response = self.request("thread/start", {"ephemeral": True, "cwd": str(root),
                                                 "sandbox": "read-only", "approvalPolicy": "never"})
        self.thread = response["thread"]["id"]
        deadline = time.monotonic() + 15
        while True:
            status = self.request("mcpServerStatus/list", {"threadId": self.thread, "serverName": SERVER})
            server = next((s for s in status["data"] if s["name"] == SERVER), None)
            if server and server.get("tools"):
                assert set(server["tools"]) == {"memory_search", "memory_get", "memory_related", "memory_propose"}
                print("Codex app-server discovered the four authorized tools.")
                return
            if (server and server.get("runtimeStatus") == "failed") or time.monotonic() > deadline:
                raise RuntimeError("Codex failed to discover Lindy tools")
            time.sleep(0.2)

    def call(self, tool, **args):
        response = self.request("mcpServer/tool/call", {
            "threadId": self.thread, "server": SERVER, "tool": tool, "arguments": args,
        })
        if response.get("isError"):
            raise RuntimeError("Tool failed " + tool)
        return response.get("structuredContent") or json.loads(response["content"][0]["text"])


def exercise_tools(app: Path, root: Path) -> None:
    check_formats(app, root, codex=True)
    home, library = root / "synthetic-codex-home", root / "synthetic-lindy"
    resources = app / "Contents/Resources"
    engine = [str(resources / "python/bin/python3.12"), "-I", "-B", "-S", str(resources / "bridge.py"), "--serve"]
    env = dict(PATH="/usr/bin:/bin", HOME=str(home), CFFIXED_USER_HOME=str(home), CODEX_HOME=str(home),
               TMPDIR=str(root / "scratch"), LINDY_DESKTOP_HOME=str(library), LANG="en_US.UTF-8")

    def desktop(action, **args):
        reply, = run(engine, env, [{"request": dict(action=action, workspace="demo", args=args)}])
        if not reply.get("ok"):
            raise RuntimeError(reply["error"])
        return reply["value"]

    assert desktop("switch", key="demo")["pending"] == 3
    grant = desktop("issue", name="Codex local", scopes=["propose"])
    config = home / "config.toml"
    _, toml = json.loads(subprocess.check_output(
        [root / "config-test", app / "Contents/MacOS/Lindy", "--stdin-token"], input=grant["token"].encode(),
    ))
    config.chmod(0o600)
    config.write_text(toml + "\nLINDY_DESKTOP_HOME = " + json.dumps(str(library), ensure_ascii=False) + "\n")
    command = ["/usr/bin/sandbox-exec", "-p", NO_IP, shutil.which("codex"), "app-server", "--listen", "stdio://"]
    with subprocess.Popen(command, env=env, cwd=root, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, bufsize=0) as process:
        try:
            client = Client(process)
            client.open(root)
            hits = client.call("memory_search", query="蓝调时刻")
            focus = next(i for i in hits["items"] if i["title"] == "蓝调时刻的曝光")
            result = client.call("memory_get", id=focus["id"])
            assert result["conditions"] and result["exceptions"]
            assert client.call("memory_related", id=result["id"])["items"]
            print("Retrieved a sample memory, conditions, exceptions and links.")
            proposal = client.call("memory_propose", title="临时交互核验", topic="合成测试", content="在窗口中核对。")
            assert proposal["status"] == "candidate"
            assert not client.call("memory_search", query="临时交互核验")["items"]
            assert desktop("refresh")["pending"] == 4
            item = desktop("get", id=proposal["id"])
            desktop("approve", id=item["id"], revision=item["revision"])
            assert client.call("memory_get", id=proposal["id"])["status"] == "active"
            print("A suggestion entered the inbox. Codex could read it after approval by the desktop API.")
            assert desktop("revoke", id=grant["id"])["revoked"]
            try:
                client.call("memory_search", query="蓝调时刻")
            except Rejected as error:
                assert error.code == -33000
            else:
                raise AssertionError("Revoked session retained access")
            print("The same Codex thread received -33000 after revocation. No model turn requested.")
        finally:
            process.stdin.close()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.terminate()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", type=Path, default=DEFAULT_APP)
    target = parser.parse_args().app.resolve()
    subprocess.run(["/usr/bin/codesign", "--verify", "--strict", "--deep", str(target)], check=True)
    with tempfile.TemporaryDirectory(prefix="lindy_tools_") as tmp:
        exercise_tools(target, Path(tmp).resolve())
