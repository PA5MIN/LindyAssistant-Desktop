"""End-to-end verification of the installed app's two stdio entry points."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_APP = ROOT / "dist" / "Lindy.app"


def check_formats(app: Path, root: Path, *, codex: bool) -> None:
    cli = root / "config-test"
    subprocess.run(["/usr/bin/xcrun", "swiftc", str(ROOT / "desktop/mac/MCPConfiguration.swift"),
                    str(ROOT / "desktop/tests/ConfigurationFixture.swift"), "-o", str(cli)], check=True)
    python = app / "Contents/Resources/python/bin/python3.12"
    parser = "import json,sys,tomllib; print(json.dumps(tomllib.loads(sys.stdin.read())))"
    for command in ['Lindy "中文" / \\ Project/Café 🚀', str(app / "Contents/MacOS/Lindy")]:
        raw, toml = json.loads(subprocess.check_output([str(cli), command]))
        config = json.loads(subprocess.check_output([str(python), "-I", "-B", "-S", "-c", parser], input=toml.encode()))
        assert config["mcp_servers"] == json.loads(raw)["mcpServers"]
        assert config["mcp_servers"]["lindy-test"] == {
            "command": command, "args": ["--mcp"], "env": {"LINDY_DESKTOP_TOKEN": "isolated_configuration_test"}
        }
    print("Native JSON and TOML configurations agree and preserve special characters in paths.")
    if codex:
        binary = shutil.which("codex")
        if not binary:
            raise RuntimeError("Codex CLI required for --codex-config")
        config_home = root / "synthetic-codex-home"
        config_home.mkdir(mode=0o700)
        scratch = root / "scratch"
        scratch.mkdir(mode=0o700)
        (config_home / "config.toml").write_text(toml, encoding="utf-8")
        env = {"HOME": str(config_home), "CODEX_HOME": str(config_home), "TMPDIR": str(scratch),
               "LINDY_DESKTOP_HOME": str(root / "synthetic-lindy"), "PATH": "/usr/bin:/bin"}
        servers = json.loads(subprocess.check_output([binary, "mcp", "list", "--json"],
                                                    cwd=config_home, env=env, timeout=30))
        server, = (s for s in servers if s["name"] == "lindy-test")
        assert server["enabled"] and server["transport"]["command"] == command
        assert server["transport"]["args"] == ["--mcp"]
        print("Codex CLI recognized the generated configuration in a temporary CODEX_HOME.")


def run(cmd: list, env: dict, records: list[dict]) -> list[dict]:
    body = "".join(json.dumps(row) + "\n" for row in records)
    result = subprocess.run(cmd, env=env, input=body.encode(), capture_output=True, timeout=25, check=True)
    return [json.loads(line) for line in result.stdout.splitlines()]


def exercise(app: Path, home: Path) -> None:
    env = dict(os.environ, LINDY_DESKTOP_HOME=str(home))
    env.pop("LINDY_DESKTOP_TOKEN", None)
    resources = app / "Contents" / "Resources"
    py = resources / "python" / "bin" / "python3.12"
    engine = [str(py), "-I", "-B", "-S", str(resources / "bridge.py"), "--serve"]
    mcp = [str(app / "Contents" / "MacOS" / "Lindy"), "--mcp"]

    def command(action, **args):
        packet = {"request": {"action": action, "workspace": "personal", "args": args}}
        result, = run(engine, env, [packet])
        if not result["ok"]:
            raise RuntimeError(result["error"])
        return result["value"]

    initial = command("switch", key="personal")
    if not initial["items"]:
        command("create", title="Aperture", content="Change one setting at a time.", topic="Workshop")
    grant = command("issue", name="Local client", scopes=["read", "propose", "tasks"])
    env["LINDY_DESKTOP_TOKEN"] = grant["token"]
    start = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "2025-11-25", "capabilities": {},
                    "clientInfo": {"name": "smoke", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
    ]

    def call(rid, name, **args):
        return {"jsonrpc": "2.0", "id": rid, "method": "tools/call", "params": {"name": name, "arguments": args}}

    replies = run(mcp, env, [
        *start, call(3, "memory_propose", topic="摄影", title="现场候选", content="从本地工具进入待确认。"),
        call(4, "memory_search"), call(5, "task_checkpoint", task_id="handoff", goal="Check light"),
        call(6, "task_resume"),
    ])
    assert len(replies) == 6
    assert "memory_evidence" not in [t["name"] for t in replies[1]["result"]["tools"]]
    assert not any(reply["result"].get("isError", False) for reply in replies)
    candidate = replies[2]["result"]["structuredContent"]
    assert candidate["status"] == "candidate"
    formal = replies[3]["result"]["structuredContent"]["items"]
    assert len(formal) == 1 and all(c["id"] != candidate["id"] for c in formal)
    assert replies[-1]["result"]["structuredContent"]["tasks"][0]["goal"] == "Check light"
    assert command("refresh")["pending"] == 1
    assert grant["token"] not in json.dumps(command("agents"))
    assert command("revoke", id=grant["id"])["revoked"]
    assert "error" in run(mcp, env, start[:1])[0]
    print("Bundled --mcp passed scoped discovery, proposal, formal-only reads, task handoff and revocation.")


def first_launch(app: Path, root: Path) -> None:
    home = root / "isolated-home"
    home.mkdir()
    store = home / "synthetic-lindy"
    env = {
        "PATH": "/usr/bin:/bin", "HOME": str(home), "TMPDIR": str(root),
        "CFFIXED_USER_HOME": str(home), "LINDY_DESKTOP_HOME": str(store), "LANG": "en_US.UTF-8",
    }
    resources = app / "Contents/Resources"
    command = [str(resources / "python/bin/python3.12"), "-I", "-B", "-S", str(resources / "bridge.py"), "--serve"]
    with subprocess.Popen([str(app / "Contents/MacOS/Lindy")], env=env, cwd=root) as process:
        try:
            deadline = time.monotonic() + 25
            selection = store / "active.json"
            while not selection.is_file():
                if time.monotonic() > deadline or process.poll() is not None:
                    raise RuntimeError("No first-run sample in the isolated store")
                time.sleep(0.1)
            assert json.loads(selection.read_text(encoding="utf-8"))["key"] == "demo"
            reply, = run(command, env, [{"request": {"action": "refresh", "workspace": "demo"}}])
            sample = reply["value"]
            assert sample["total"] == 27 and sample["pending"] == 3
            assert process.poll() is None
        finally:
            if process.poll() is None:
                process.terminate()
    print("Native first launch created 24 confirmed memories and 3 pending suggestions in isolation.")


def main() -> None:
    parser = argparse.ArgumentParser()
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--app", type=Path, default=DEFAULT_APP)
    source.add_argument("--zip", type=Path, help="Unpack a trusted local build to a temporary Unicode path")
    parser.add_argument("--launch", action="store_true", help="Open a window with a temporary store")
    parser.add_argument("--codex-config", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="lindy_bundle_") as tmp:
        root = Path(tmp).resolve()
        app = args.app.resolve()
        if args.zip:
            target = root / "中文 空格 🪴"
            target.mkdir()
            subprocess.run(["/usr/bin/ditto", "-x", "-k", str(args.zip.resolve()), str(target)], check=True)
            app = target / "Lindy.app"
        subprocess.run(["/usr/bin/codesign", "--verify", "--strict", "--deep", str(app)], check=True)
        check_formats(app, root, codex=args.codex_config)
        exercise(app, root / "synthetic-lindy")
        if args.launch:
            first_launch(app, root)


if __name__ == "__main__":
    main()
