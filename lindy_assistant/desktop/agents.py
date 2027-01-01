"""User-issued local grants, stored separately from portable memory backups."""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from ..backup import _scan_text_for_secrets
from ..fsutil import atomic_write_json, file_lock
from ..paths import read_instance_id
from ..scope import compute_rules_hash
from .workspace import Library, RequestError, directory, resolve, text

SCOPES = ("read", "propose", "evidence", "tasks")
MAX_ACTIVITY = 100


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _binding(lib: Library) -> str:
    instance = read_instance_id(lib.paths)
    if not instance:
        raise RequestError("workspace_changed")
    identity = json.dumps([lib.key, instance, lib.gid])
    return hashlib.sha256(identity.encode()).hexdigest()


def _load(path: Path) -> dict:
    if not path.exists():
        return {"version": 1, "agents": [], "activity": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    if data["version"] != 1 or not isinstance(data["agents"], list) or not isinstance(data["activity"], list):
        raise RequestError("invalid_grants")
    return data


def _public(grant: dict) -> dict:
    return {field: grant[field] for field in ("id", "name", "scopes", "created", "lastUsed")}


def issue(home: Path, key: str, name: str, scopes: list[str]) -> dict:
    name = text(name, 64)
    if (not name.isprintable() or _scan_text_for_secrets(name)
            or not isinstance(scopes, list) or any(s not in SCOPES for s in scopes)):
        raise RequestError("invalid_grant")
    lib = resolve(home, key)
    lib.require_connected()
    grant_id = uuid.uuid4().hex
    token = f"lindy_mcp_{key}.{grant_id}.{secrets.token_urlsafe(32)}"
    grant = {
        "id": grant_id, "binding": _binding(lib), "name": name,
        "scopes": [s for s in SCOPES if s == "read" or s in scopes],
        "created": _now(), "lastUsed": "", "digest": hashlib.sha256(token.encode()).hexdigest(),
    }
    path = directory(home, key) / "agents.json"
    with file_lock(path.with_suffix(".lock")):
        data = _load(path)
        data["agents"].insert(0, grant)
        atomic_write_json(path, data)
    return {**_public(grant), "token": token}


def list_agents(home: Path, key: str) -> dict:
    binding = _binding(resolve(home, key))
    data = _load(directory(home, key) / "agents.json")
    return {
        "agents": [_public(g) for g in data["agents"] if g["binding"] == binding],
        "activity": [
            {field: a[field] for field in ("name", "tool", "time", "ok")}
            for a in data["activity"] if a["binding"] == binding
        ],
    }


def revoke(home: Path, key: str, grant_id: str) -> dict:
    if not isinstance(grant_id, str) or not re.fullmatch(r"[a-f0-9]{32}", grant_id):
        raise RequestError("invalid_grant")
    path = directory(home, key) / "agents.json"
    if not path.is_file():
        return {"id": grant_id, "revoked": True}
    with file_lock(path.with_suffix(".lock")):
        data = _load(path)
        remaining = [grant for grant in data["agents"] if grant["id"] != grant_id]
        if len(remaining) != len(data["agents"]):
            data["agents"] = remaining
            atomic_write_json(path, data)
    return {"id": grant_id, "revoked": True}


@dataclass(frozen=True)
class Credential:
    home: Path
    key: str
    grant_id: str
    digest: str

    @classmethod
    def parse(cls, home: Path, token: str) -> Credential:
        parsed = re.fullmatch(r"lindy_mcp_([a-z0-9]{4,32})\.([a-f0-9]{32})\.[a-zA-Z0-9_-]{43}", token)
        if not parsed:
            raise RequestError("grant_unavailable")
        key, grant_id = parsed.groups()
        directory(home, key)
        return cls(home, key, grant_id, hashlib.sha256(token.encode()).hexdigest())

    @property
    def path(self) -> Path:
        return directory(self.home, self.key) / "agents.json"

    def _match(self, data: dict) -> tuple[dict, str]:
        for grant in data["agents"]:
            if grant["id"] == self.grant_id and hmac.compare_digest(grant["digest"], self.digest):
                lib = resolve(self.home, self.key)
                lib.require_connected()
                scopes = grant["scopes"]
                if (grant["binding"] == _binding(lib) and isinstance(scopes, list)
                        and "read" in scopes and all(s in SCOPES for s in scopes)):
                    return grant, compute_rules_hash(lib.rules)
        raise RequestError("grant_unavailable")

    def authorize(self) -> dict:
        grant, rules_hash = self._match(_load(self.path))
        return {**_public(grant), "rulesHash": rules_hash}

    def finish(self, original: dict, tool: str, ok: bool) -> None:
        """Recheck revocation before releasing any result, including a long-running read."""
        with file_lock(self.path.with_suffix(".lock")):
            data = _load(self.path)
            grant, rules_hash = self._match(data)
            if grant["scopes"] != original["scopes"] or rules_hash != original["rulesHash"]:
                raise RequestError("grant_unavailable")
            grant["lastUsed"] = _now()
            event = {
                "binding": grant["binding"], "name": grant["name"], "tool": tool,
                "time": grant["lastUsed"], "ok": ok,
            }
            data["activity"] = [event, *data["activity"][:MAX_ACTIVITY - 1]]
            atomic_write_json(self.path, data)
