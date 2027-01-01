"""Check the trusted local release. Native Windows also runs the actual executable."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import zipfile

from build_windows import DIST, NAME, ROOT, digest, verify


def launch(exe, home, env):
    store = home / "first-start"
    process = subprocess.Popen([str(exe)], env=dict(env, LINDY_DESKTOP_HOME=str(store)), cwd=exe.parent)
    try:
        deadline = time.monotonic() + 45
        state = store / "active.json"
        while not state.exists():
            if time.monotonic() > deadline or process.poll() is not None:
                raise RuntimeError("The Windows release did not initialize its sample")
            time.sleep(0.1)
        assert json.loads(state.read_text(encoding="utf-8"))["key"] == "demo"
        time.sleep(1)
        assert process.poll() is None
        print("Lindy.exe reached first launch with a temporary sample library")
    finally:
        if process.poll() is None:
            process.terminate()
        process.wait(timeout=15)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--electron", type=Path, help="Optional host Electron executable for automated UI checks")
    args = parser.parse_args()
    zip_path = DIST / f"{NAME}.zip"
    assert digest(zip_path) == (DIST / f"{NAME}.sha256").read_text().split()[0]
    with tempfile.TemporaryDirectory(prefix="lindy_test_") as tmp:
        home = Path(tmp).resolve()
        folder = home / "解压 到此"
        with zipfile.ZipFile(zip_path) as package:
            assert package.testzip() is None
            assert all(n.startswith("Lindy/") and ".." not in n.split("/") for n in package.namelist())
            package.extractall(folder)
        bundle = folder / "Lindy"
        verify(bundle)
        res = bundle / "resources"
        for directory, source in [(res / "core/lindy_assistant",ROOT / "lindy_assistant"),
                                  (res / "app/ui",ROOT / "desktop/ui")]:
            for item in directory.rglob("*"):
                if item.is_file():
                    assert item.read_bytes() == (source / item.relative_to(directory)).read_bytes(), item.name
        assert (res / "core/bridge.py").read_bytes() == (ROOT / "desktop/bridge.py").read_bytes()
        for item in (res / "app").iterdir():
            if item.is_file() and item.name != "package.json":
                assert item.read_bytes() == (ROOT / "desktop/windows" / item.name).read_bytes(), item.name
        print("Passed ZIP, SHA-256, x64 binary and application source checks.",flush=True)
        env = {k:v for k,v in os.environ.items() if not k.startswith(("LINDY_","ELECTRON_"))}
        for key in ("HOME","APPDATA","LOCALAPPDATA","CFFIXED_USER_HOME","XDG_DATA_HOME","XDG_CONFIG_HOME"):
            data = home / key
            data.mkdir()
            env[key] = str(data)
        if os.name == "nt":
            python = res / "python/python.exe"
            launch(bundle / "Lindy.exe",home,env)
        else:
            import sys
            python = Path(sys.executable).resolve()
            print("Non-Windows host: using host Python for packaged sources. No Windows binaries executed.",flush=True)
        subprocess.run(["node", ROOT / "desktop/tests/windows_runtime.cjs", python, res, home / "MCP 客户端"],
                       env=env,check=True,timeout=90)
        if args.electron:
            env.update(LINDY_TEST_RESOURCES=str(res), LINDY_TEST_PYTHON=str(python), LINDY_TEST_TEMP=str(home))
            subprocess.run([args.electron.resolve(),ROOT / "desktop/tests/windows.cjs"],cwd=home,env=env,
                           check=True,timeout=150)


if __name__ == "__main__":
    main()
