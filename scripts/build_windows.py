"""Build the offline Lindy x64 ZIP on Windows, macOS or Linux with Python 3.10+ and Node 22+."""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tarfile
import tempfile
from urllib.request import urlopen
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build" / "windows"
CACHE = BUILD / "verified"
DIST = ROOT / "dist"
DESKTOP = ROOT / "desktop"
WINDOWS = DESKTOP / "windows"
NAME = "Lindy-Windows-x64"
ELECTRON = "45.8.3"
PYTHON = "3.14.11"
INPUTS = {
    "electron": (
        f"https://github.com/electron/electron/releases/download/v{ELECTRON}/electron-v{ELECTRON}-win32-x64.zip",
        "ecd177071a451c969516cc945187ea1c9dcd5c95804c852081e8d36a994c7600",
    ),
    "python": (
        f"https://www.python.org/ftp/python/{PYTHON}/python-{PYTHON}-embed-amd64.zip",
        "52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964",
    ),
    "pe-library": (
        "https://registry.npmjs.org/pe-library/-/pe-library-2.0.3.tgz",
        "sha512-+iR+uRyBpBfhnxgP2ia1hh1rQ2Gu+TzCV75E0nSql/pWGQw/BwY2QUaOWX8/qIsrQiqVdYaOIIYRfrBuRu4PXw==",
    ),
    "resedit": (
        "https://registry.npmjs.org/resedit/-/resedit-3.1.1.tgz",
        "sha512-YP6HNcXm2VIZN9Fl2iq8En3RpEfBFtKY2lKd1HLpnwjokr6nk39pnTO5Eby8OeQVjhRI4qZeUt4brWf43K/EGg==",
    ),
}


def digest(file: Path, algorithm="sha256") -> str:
    state = hashlib.new(algorithm)
    with file.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            state.update(chunk)
    if algorithm == "sha512":
        return "sha512-" + base64.b64encode(state.digest()).decode()
    return state.hexdigest()


def fetch(name: str, offline: bool) -> Path:
    url, expected = INPUTS[name]
    target = CACHE / url.rsplit("/", 1)[1]
    algorithm = "sha512" if expected.startswith("sha512-") else "sha256"
    if target.is_file() and digest(target, algorithm) == expected:
        return target
    if offline:
        raise SystemExit(f"Missing or invalid input {target.name}")
    with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
        part = Path(tmp) / target.name
        with urlopen(url, timeout=120) as response, part.open("wb") as stream:
            shutil.copyfileobj(response, stream)
        if digest(part, algorithm) != expected:
            raise SystemExit(f"Download failed verification for {name}")
        part.replace(target)
    return target


def resources(folder: Path, inputs: dict[str, Path], exe: Path, version: str) -> None:
    for name in ("resedit", "pe-library"):
        with tarfile.open(inputs[name]) as source:
            for member in source:
                if not member.isfile() or not member.name.startswith("package/") or ".." in Path(member.name).parts:
                    continue
                file = folder / "node_modules" / name / member.name.removeprefix("package/")
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(source.extractfile(member).read())
    script = folder / "brand.mjs"
    shutil.copyfile(WINDOWS / script.name, script)
    subprocess.run(["node", str(script), str(exe), str(WINDOWS / "icon.png"), version], check=True, cwd=folder)


def populate(base: Path, inputs: dict[str, Path]) -> None:
    version_file = ROOT / "lindy_assistant/desktop/__init__.py"
    version = re.search(r'^VERSION = "(\d+\.\d+\.\d+)"$', version_file.read_text(), re.MULTILINE)[1]
    with zipfile.ZipFile(inputs["electron"]) as package:
        for item in package.infolist():
            if item.filename in {"resources/default_app.asar", "locales/"}:
                continue
            if item.filename.startswith("locales/") and item.filename not in {"locales/en-US.pak", "locales/zh-CN.pak"}:
                continue
            package.extract(item, base)
    exe = base / "Lindy.exe"
    (base / "electron.exe").rename(exe)
    (base / "electron_wer.dll").rename(base / "Lindy_wer.dll")
    resources(base.parent, inputs, exe, version)
    res = base / "resources"
    with zipfile.ZipFile(inputs["python"]) as package:
        package.extractall(res / "python")
    app, core = res / "app", res / "core"
    app.mkdir()
    core.mkdir()
    for name in ("main.cjs", "preload.cjs", "runtime.cjs", "shell.cjs", "icon.png", "clipboard_win.py"):
        shutil.copyfile(WINDOWS / name, app / name)
    (app / "package.json").write_text(json.dumps({
        "name": "lindy-desktop", "productName": "Lindy", "version": version, "main": "main.cjs",
        "license": "GPL-3.0-only", "private": True,
    }, indent=2), encoding="utf-8")
    for src, dest, suffixes in [(DESKTOP / "ui", app / "ui", {".js", ".html", ".css"}),
                                (ROOT / "lindy_assistant", core / "lindy_assistant", {".py"})]:
        for path in src.rglob("*"):
            if path.is_file() and path.suffix in suffixes and not path.is_symlink():
                target = dest / path.relative_to(src)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target)
    shutil.copyfile(DESKTOP / "bridge.py", core / "bridge.py")
    for src in [ROOT / "LICENSE", ROOT / "THIRD_PARTY_NOTICES.md", Path(__file__).resolve(), WINDOWS / "brand.mjs"]:
        shutil.copyfile(src, res / src.name)
    shutil.copyfile(WINDOWS / "README.txt", base / "README.txt")


def verify(base: Path) -> None:
    for binary in [base / "Lindy.exe", base / "resources/python/python.exe", *base.rglob("*.pyd"), *base.rglob("*.dll")]:
        with binary.open("rb") as f:
            f.seek(60)
            f.seek(struct.unpack("<I", f.read(4))[0])
            if f.read(6) != b"PE\x00\x00\x64\x86":
                raise ValueError(f"Not a Windows x64 binary: {binary.name}")
    if b"ENABLE_FTS5" not in (base / "resources/python/sqlite3.dll").read_bytes():
        raise ValueError("SQLite needs FTS5")
    for file in base.rglob("*"):
        if file.name in {"agents.json", "active.json", "library.json", "default_app.asar"} or \
                file.suffix in {".sqlite", ".db", ".onnx", ".pyc", ".gguf"}:
            raise ValueError(f"Unexpected file {file.name}")
    if not (base / "resources/app/ui/index.html").is_file():
        raise ValueError("Missing UI")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    DIST.mkdir(exist_ok=True)
    inputs = {name: fetch(name, args.offline) for name in INPUTS}
    with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
        folder = Path(tmp)
        base = folder / "Lindy"
        populate(base, inputs)
        verify(base)
        archive = folder / f"{NAME}.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as package:
            for file in sorted(base.rglob("*")):
                if file.is_file():
                    package.write(file, file.relative_to(folder).as_posix())
        with zipfile.ZipFile(archive) as package:
            if package.testzip():
                raise ValueError("Corrupt ZIP")
            print(f"{len(package.namelist())} files verified")
        checksum = digest(archive)
        archive.replace(DIST / archive.name)
        (DIST / f"{NAME}.sha256").write_text(f"{checksum}  {archive.name}\n", encoding="ascii")
        print(archive.name, checksum)


if __name__ == "__main__":
    main()
