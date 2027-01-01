"""Exercise the native window and isolated bundled engine. No screenshots of the desktop."""
from __future__ import annotations

import argparse
from contextlib import closing
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import uuid

from test_macos_bundle import exercise

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build" / "macos"


def prepare_review(home: Path) -> Path:
    sys.path.insert(0, str(ROOT))
    from lindy_assistant.desktop.application import dispatch

    graph = home.parent / "review-source"
    pages = graph / "pages"
    pages.mkdir(parents=True)
    source = pages / "雨后的阳台.md"
    source.write_text("每周浇水两次。", encoding="utf-8")
    (pages / "排除示例.md").write_text("Synthetic exclusion.", encoding="utf-8")
    (pages / "日照时间.md").write_text("Synthetic catalog page.", encoding="utf-8")
    key = dispatch(home, {"action": "connect", "args": {"name": "阳台花园", "exclusions": ["排除"]}},
                   selected=graph)["workspace"]

    def run(action, **args):
        return dispatch(home, {"action": action, "workspace": key, "args": args})

    catalog = run("sources")
    assert len(catalog["pages"]) == 2
    run("permissions", hash=catalog["hash"], changes=[{"page": source.stem, "scope": "core"}])
    fp = run("readPage", page=source.stem)["fingerprint"]
    run("create", title="什么时候给薄荷浇水", topic="园艺", source=source.stem, fingerprint=fp,
        content="每周给薄荷浇两次水。", conditions=["花盆排水通畅"], exceptions=["雨后暂缓浇水"])
    source.write_text("先摸盆土，表面两厘米干透后再浇透。\n\n排水通畅时，清早浇水更容易观察土壤状态。", encoding="utf-8")
    return source


def prepare_large(home: Path) -> None:
    from lindy_assistant.desktop.workspace import create, select
    from lindy_assistant.knowledge import DIALOGUE_SOURCE_PAGE
    from lindy_assistant.search_index import rebuild_fts_index
    from lindy_assistant.store import open_store

    lib = create(home, "长时记忆")
    with closing(open_store(lib.paths.state_db)) as conn:
        ids = [str(uuid.uuid4()) for _ in range(3023)]
        rows = [
            (kid, lib.gid, "分组 " + str(i % 6),
             "较早的候选" if i == 0 else "石桥的倒影" if i == 1 else f"记忆 {i:04d}",
             "雨后湖面和远山。" if i == 1 else "用于检查跨页选择和主题筛选的虚构内容。",
             "candidate" if i == 0 else "experience", "candidate" if i == 0 else "active")
            for i, kid in enumerate(ids)
        ]
        conn.executemany("""
            INSERT INTO knowledge_items
                (knowledge_id, graph_id, topic, title, content, kind, status, created_at, updated_at,
                 conditions_json, exceptions_json, unverified_notes_json, revision, created_by, updated_by)
            VALUES (?, ?, ?, ?, ?, ?, ?, '2026-12-01', '2026-12-01', '[]', '[]', '[]', 1, '我', '我')
        """, rows)
        conn.executemany("""
            INSERT INTO knowledge_sources (knowledge_id, graph_id, source_page, source_fingerprint, role)
            VALUES (?, ?, ?, 'synthetic', 'primary')
        """, [(kid, lib.gid, DIALOGUE_SOURCE_PAGE) for kid in ids])
        conn.commit()
        rebuild_fts_index(conn, graph_id=lib.gid)
    select(home, lib.key)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-build", action="store_true")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--script", type=Path, default=ROOT / "desktop" / "tests" / "mac.js")
    parser.add_argument("--screenshots", type=Path, default=BUILD / "ui")
    args = parser.parse_args()
    if not args.skip_build:
        cmd = [sys.executable, str(ROOT / "scripts" / "build_macos.py"), "--testing"]
        subprocess.run(cmd + (["--offline"] if args.offline else []), check=True, cwd=ROOT)
    target = args.screenshots.resolve()
    target.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(prefix="lindy_ui_") as tmp:
        environment = dict(os.environ, LINDY_DESKTOP_HOME=str(Path(tmp) / "synthetic-lindy"),
                           LINDY_UI_TEST_SCRIPT=str(args.script.resolve()), LINDY_UI_CAPTURE=str(target))
        environment.pop("LINDY_DESKTOP_TOKEN", None)
        binary = BUILD / "LindyTest.app" / "Contents" / "MacOS" / "Lindy"
        result = subprocess.run([str(binary)], env=environment, cwd=tmp, timeout=120)
        if not result.returncode and args.script.resolve() == ROOT / "desktop" / "tests" / "mac.js":
            environment["LINDY_UI_TEST_SCRIPT"] = str(ROOT / "desktop" / "tests" / "restart.js")
            environment["LINDY_UI_CAPTURE"] = tmp
            with subprocess.Popen([str(binary)], env=environment, cwd=tmp) as process:
                try:
                    deadline = time.monotonic() + 25
                    while not (Path(tmp) / "ready.png").exists():
                        if process.poll() is not None or time.monotonic() > deadline:
                            raise RuntimeError("Second launch did not show the saved memory")
                        time.sleep(0.1)
                    exercise(binary.parents[2], Path(environment["LINDY_DESKTOP_HOME"]))
                    if code := process.wait(timeout=40):
                        sys.exit(code)
                finally:
                    if process.poll() is None:
                        process.terminate()
            source = prepare_review(Path(environment["LINDY_DESKTOP_HOME"]))
            original = source.read_bytes()
            environment["LINDY_UI_TEST_SCRIPT"] = str(ROOT / "desktop" / "tests" / "review.js")
            environment["LINDY_UI_CAPTURE"] = str(target)
            result = subprocess.run([str(binary)], env=environment, cwd=tmp, timeout=100)
            assert original == source.read_bytes()
            if not result.returncode:
                prepare_large(Path(environment["LINDY_DESKTOP_HOME"]))
                environment["LINDY_UI_TEST_SCRIPT"] = str(ROOT / "desktop" / "tests" / "large.js")
                result = subprocess.run([str(binary)], env=environment, cwd=tmp, timeout=100)
        sys.exit(result.returncode)


if __name__ == "__main__":
    main()
