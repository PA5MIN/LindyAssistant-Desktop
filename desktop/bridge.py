"""Private stdio framing for desktop windows. The same runtime can serve MCP separately."""
from __future__ import annotations

import json
import os
import re
import sqlite3
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root if (root / "lindy_assistant").is_dir() else root.parent))

from lindy_assistant.desktop.application import dispatch
from lindy_assistant.desktop.workspace import RequestError
from lindy_assistant.fsutil import LockBusyError
from lindy_assistant.scope import RulesUnavailableError
from lindy_assistant.store import RetrievalStoreError

MAX_FRAME = 1024 * 1024


def response(home: Path, raw: bytes) -> dict:
    try:
        packet = json.loads(raw)
        if not isinstance(packet, dict) or not isinstance(packet.get("request"), dict):
            raise RequestError("invalid_request")
        selected = Path(packet["selected"]) if "selected" in packet else None
        graph = Path(packet["graph"]) if "graph" in packet else None
        data = dispatch(home, packet["request"], selected=selected, graph=graph)
        return {"ok": True, "value": data}
    except (RequestError, RulesUnavailableError, RetrievalStoreError) as exc:
        key = str(exc).split(":")[0]
        error = key if re.fullmatch(r"[a-z0-9_]{1,85}", key) else "operation_failed"
    except LockBusyError:
        error = "busy"
    except PermissionError:
        error = "access_denied"
    except FileNotFoundError:
        error = "not_found"
    except sqlite3.Error:
        error = "database_error"
    except (UnicodeError, ValueError, TypeError, KeyError):
        error = "invalid_request"
    except Exception:
        error = "operation_failed"
    return {"ok": False, "error": error}


def main() -> int:
    os.umask(0o077)
    override = os.environ.get("LINDY_DESKTOP_HOME")
    if override:
        home = Path(override)
    elif os.name == "nt":
        home = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "Lindy Desktop"
    else:
        home = Path.home() / "Library" / "Application Support" / "Lindy Desktop"
    if not home.is_absolute():
        return 2
    home = home.resolve()
    if sys.argv[1:] == ["--mcp"]:
        from lindy_assistant.desktop.mcp import serve
        return serve(home)
    if sys.argv[1:] != ["--serve"]:
        return 2
    while True:
        line = sys.stdin.buffer.readline(MAX_FRAME + 1)
        if not line:
            return 0
        if len(line) > MAX_FRAME:
            return 2
        result = response(home, line)
        sys.stdout.buffer.write(json.dumps(result, ensure_ascii=True, separators=(",", ":")).encode("ascii") + b"\n")
        sys.stdout.buffer.flush()


if __name__ == "__main__":
    raise SystemExit(main())
