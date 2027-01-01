#!/usr/bin/env python3
"""Build a self-contained Apple Silicon Lindy app, ZIP and drag-to-install disk image."""
from __future__ import annotations

import argparse
import hashlib
import os
import platform
import plistlib
import re
import shutil
import subprocess
import tarfile
import tempfile
import zipfile
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESKTOP = ROOT / "desktop"
NATIVE = DESKTOP / "mac"
BUILD = ROOT / "build" / "macos"
DIST = ROOT / "dist"
PYTHON = "python/bin/python3.12"
STDLIB = Path("python/lib/python3.12")
BASENAME = "Lindy-macOS-arm64"
ARCHIVES = {
    "python.tar.gz": (
        "https://github.com/astral-sh/python-build-standalone/releases/download/20261215/"
        "cpython-3.12.16%2B20261215-aarch64-apple-darwin-install_only_stripped.tar.gz",
        "608715a9847420a9928bdf8d2fb8138b85fdd688880a5f957c25513160597255",
    ),
    "python-licenses.tar.gz": (
        "https://codeload.github.com/astral-sh/python-build-standalone/tar.gz/refs/tags/20261215",
        "05b0f102c23732e11ebeab2a65e5e16c378cd786eaf59c4337772ec15f023fb0",
    ),
}
SKIP_LIB = {
    "config-3.12-darwin", "curses", "dbm", "ensurepip", "idlelib", "lib2to3", "pydoc_data",
    "site-packages", "test", "tests", "tkinter", "turtle.py", "turtledemo", "venv", "__pycache__",
}
SKIP_EXTENSIONS = {
    "_tkinter", "_dbm", "_curses", "_curses_panel", "readline", "_xxtestfuzz", "xxsubtype",
}
RUNTIME_LICENSES = (
    "bzip2", "cpython", "expat", "libffi", "liblzma", "libuuid", "mpdecimal",
    "openssl-3", "sqlite", "zlib", "zlib-ng",
)


def run(*argv: str | Path) -> None:
    result = subprocess.run(argv, cwd=ROOT, stderr=subprocess.PIPE, text=True)
    if result.returncode:
        raise SystemExit(result.stderr.strip() or f"{argv[0]} exited with {result.returncode}")
    if "swiftc" in argv and result.stderr.strip():
        print(result.stderr.rstrip())


def verified_archive(name: str, offline: bool) -> Path:
    url, expected = ARCHIVES[name]
    path = BUILD / name
    if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == expected:
        return path
    if offline:
        raise SystemExit(f"Missing or invalid {path}. Run without --offline to fetch a verified copy.")
    print(f"Downloading {name}", flush=True)
    with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
        part = Path(tmp) / name
        run("/usr/bin/curl", "-q", "--proto", "=https", "-fsSL", "--retry", "3", "-o", part, url)
        if hashlib.sha256(part.read_bytes()).hexdigest() != expected:
            raise SystemExit(f"Unexpected SHA-256 for {name}")
        part.replace(path)
    return path


def extract_runtime(archive: Path, target: Path) -> None:
    with tarfile.open(archive, "r:gz") as tar:
        for entry in tar:
            rel = Path(entry.name)
            if not entry.isfile() or ".." in rel.parts:
                continue
            if rel.is_relative_to(STDLIB):
                if SKIP_LIB.intersection(rel.parts) or rel.name.split(".")[0] in SKIP_EXTENSIONS:
                    continue
                if rel.suffix not in {".py", ".so", ".txt"}:
                    continue
            elif entry.name != PYTHON:
                continue
            dest = target / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            with tar.extractfile(entry) as source, dest.open("wb") as output:
                shutil.copyfileobj(source, output)
            dest.chmod(0o755 if dest.suffix == ".so" or entry.name == PYTHON else 0o644)


def binaries(base: Path) -> list[Path]:
    return [base / PYTHON, *sorted((base / STDLIB / "lib-dynload").glob("*.so"))]


@contextmanager
def lock(name: str):
    import fcntl

    with (BUILD / f".{name}.lock").open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def runtime_digest(path: Path) -> str:
    digest = hashlib.sha256()
    for file in sorted(path.rglob("*")):
        if file.is_symlink():
            return ""
        if file.is_file():
            digest.update(os.fsencode(file.relative_to(path)))
            digest.update(file.stat().st_mode.to_bytes(4, "big"))
            digest.update(hashlib.sha256(file.read_bytes()).digest())
    return digest.hexdigest()


def private_runtime(offline: bool) -> Path:
    archive = verified_archive("python.tar.gz", offline)
    version = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:16]
    cache = BUILD / ("runtime-" + version)
    marker = cache / "sha256"
    with lock("runtime"):
        if marker.is_file() and marker.stat().st_size == 64 and runtime_digest(cache / "python") == marker.read_text():
            return cache / "python"
        with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
            stage = Path(tmp) / "runtime"
            extract_runtime(archive, stage)
            run("/usr/bin/codesign", "--timestamp=none", "--force", "--sign", "-", *binaries(stage))
            run("/usr/bin/codesign", "--verify", "--strict", *binaries(stage))
            (stage / "sha256").write_text(runtime_digest(stage / "python"))
            if cache.exists():
                cache.rename(Path(tmp) / "incomplete")
            stage.rename(cache)
    return cache / "python"


def copy_file(source: Path, target: Path) -> None:
    if not source.is_file() or source.is_symlink():
        raise SystemExit(f"Missing or linked build input {source}")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    target.chmod(0o644)


def copy_resources(source: Path, target: Path, extensions: set[str]) -> None:
    for path in sorted(source.rglob("*")):
        rel = path.relative_to(source)
        if path.suffix not in extensions or not path.is_file():
            continue
        if any(p.startswith(".") or p in {"tests", "test", "spec", "__pycache__"} for p in rel.parts):
            continue
        if re.search(r"(\.spec|\.test)\.[^.]+$", path.name):
            continue
        copy_file(path, target / rel)


def licenses(resources: Path, archive: Path) -> None:
    folder = resources / "Licenses"
    copy_file(ROOT / "LICENSE", folder / "GPL-3.0.txt")
    copy_file(ROOT / "THIRD_PARTY_NOTICES.md", folder / "THIRD_PARTY_NOTICES.md")
    copy_file(NATIVE / "THIRD_PARTY_NOTICES.txt", resources / "THIRD_PARTY_NOTICES.txt")
    upstream = folder / "Python"
    upstream.mkdir()
    with tarfile.open(archive, "r:gz") as tar:
        for name in ["LICENSE", *[f"LICENSE.{lib}.txt" for lib in RUNTIME_LICENSES]]:
            with tar.extractfile(f"python-build-standalone-20261215/{name}") as source:
                (upstream / name).write_bytes(source.read())


def bundle(app: Path, runtime: Path, notices: Path, testing: bool) -> None:
    output = app / "Contents" / "MacOS"
    resources = app / "Contents" / "Resources"
    output.mkdir(parents=True)
    metadata = plistlib.loads((NATIVE / "Info.plist").read_bytes())
    version_file = ROOT / "lindy_assistant" / "desktop" / "__init__.py"
    version = re.search(r'^VERSION = "(\d+\.\d+\.\d+)"$', version_file.read_text(), re.MULTILINE)
    if not version:
        raise SystemExit("Missing desktop VERSION")
    metadata.update(CFBundleShortVersionString=version[1], CFBundleVersion=version[1])
    if testing:
        metadata["CFBundleIdentifier"] += ".testing"
        metadata.update(CFBundleName="LindyTest", CFBundleDisplayName="LindyTest")
    (app / "Contents" / "Info.plist").write_bytes(plistlib.dumps(metadata))
    swift = sorted(path for path in NATIVE.glob("*.swift") if not path.name.startswith("."))
    target = "arm64-apple-macosx" + metadata["LSMinimumSystemVersion"]
    run("/usr/bin/xcrun", "swiftc", "-swift-version", "5", "-target", target, "-O",
        "-file-prefix-map", f"{ROOT}=.", "-framework", "AppKit", "-framework", "WebKit",
        *(["-D", "TESTING"] if testing else []), *swift, "-o", output / "Lindy")
    shutil.copytree(runtime, resources / "python", copy_function=shutil.copy)
    copy_resources(ROOT / "lindy_assistant", resources / "lindy_assistant", {".py"})
    copy_resources(DESKTOP / "ui", resources / "ui",
                   {".js", ".mjs", ".html", ".css", ".svg", ".webp", ".png", ".woff2"})
    copy_file(DESKTOP / "bridge.py", resources / "bridge.py")
    licenses(resources, notices)
    icon = DESKTOP / "artwork" / "Icon.swift"
    run("/usr/bin/xcrun", "swift", icon, resources / "AppIcon.icns")
    for source in [*swift, icon, NATIVE / "Info.plist", NATIVE / "THIRD_PARTY_NOTICES.txt", Path(__file__).resolve()]:
        copy_file(source, resources / "Source" / source.relative_to(ROOT))
    run("/usr/bin/codesign", "--timestamp=none", "--force", "--sign", "-", app)
    verify_app(app)


def verify_app(app: Path) -> None:
    resources = app / "Contents" / "Resources"
    run("/usr/bin/codesign", "--verify", "--strict", *binaries(resources))
    run("/usr/bin/codesign", "--verify", "--deep", "--strict", app)
    run("/usr/bin/plutil", "-lint", "-s", app / "Contents" / "Info.plist")
    for rel in ("AppIcon.icns", "ui/index.html", "bridge.py", "python/lib/python3.12/LICENSE.txt"):
        if not (resources / rel).stat().st_size:
            raise SystemExit(f"Empty resource {rel}")
    run(resources / PYTHON, "-I", "-B", "-S", "-c", """
import pathlib, sqlite3, sys, zipfile
root = pathlib.Path(sys.executable).resolve().parents[2]
assert all(pathlib.Path(p).resolve().is_relative_to(root / "python") for p in sys.path)
sys.path.insert(0, str(root))
import lindy_assistant.__main__, lindy_assistant.desktop.application
sqlite3.connect(":memory:").execute("CREATE VIRTUAL TABLE docs USING fts5(title, content)")
""")


def package(app: Path) -> tuple[Path, Path]:
    folder = app.parent.parent
    archive = folder / f"{BASENAME}.zip"
    image = folder / f"{BASENAME}.dmg"
    # Preserve executable permissions without recording local Unix owner IDs.
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle_zip:
        for source in sorted(app.rglob("*")):
            if source.is_symlink():
                raise ValueError("Unexpected link in application bundle")
            bundle_zip.write(source, source.relative_to(app.parent))
    run("/usr/bin/ditto", "-x", "-k", archive, folder / "unpacked")
    verify_app(folder / "unpacked" / app.name)
    (app.parent / "Applications").symlink_to("/Applications", target_is_directory=True)
    run("/usr/bin/hdiutil", "create", "-quiet", "-volname", "Lindy", "-srcfolder", app.parent,
        "-fs", "HFS+", "-format", "UDZO", image)
    run("/usr/bin/hdiutil", "verify", "-quiet", image)
    return archive, image


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="Use only verified downloads in build/macos.")
    parser.add_argument("--app-only", action="store_true", help="Skip creating the ZIP and DMG.")
    parser.add_argument("--testing", action="store_true", help="Build only build/macos/LindyTest.app with -D TESTING.")
    args = parser.parse_args()
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        raise SystemExit("Build on Apple Silicon macOS with the Xcode Command Line Tools.")
    BUILD.mkdir(parents=True, exist_ok=True)
    dest = BUILD if args.testing else DIST
    dest.mkdir(parents=True, exist_ok=True)
    runtime = private_runtime(args.offline)
    notices = verified_archive("python-licenses.tar.gz", args.offline)
    with lock("testing" if args.testing else "release"), tempfile.TemporaryDirectory(dir=BUILD) as tmp:
        app = Path(tmp) / "volume" / ("LindyTest.app" if args.testing else "Lindy.app")
        bundle(app, runtime, notices, args.testing)
        archives = () if args.app_only or args.testing else package(app)
        previous = Path(tmp) / "previous.app"
        installed = dest / app.name
        if installed.exists():
            installed.rename(previous)
        try:
            app.replace(installed)
        except OSError:
            if previous.exists():
                previous.rename(installed)
            raise
        print(installed.relative_to(ROOT))
        for archive in archives:
            print(archive.replace(dest / archive.name).relative_to(ROOT))


if __name__ == "__main__":
    main()
