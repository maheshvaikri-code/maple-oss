"""Private Studio account provisioning and process-local authorization."""

from __future__ import annotations

import json
import os
import stat
import sys
from getpass import getpass
from pathlib import Path
from secrets import token_bytes
from typing import Any

from maple._http_contract import decode_object
from tools._studio_auth import Attempts, LocalCredentials, Sessions, create_local
from tools._studio_data import StudioData
from tools._studio_oidc import OIDC


def enroll(
    path: Path, username: str, tenant: str, workspace: str, operator: str, role: str
) -> None:
    """Interactive, create-only enrollment on a private POSIX workstation."""
    if (
        os.name != "posix"
        or not sys.stdin.isatty()
        or not sys.stderr.isatty()
        or path.exists()
    ):
        raise ValueError("Use a terminal and a new path")
    password = getpass("New password (12–256 printable characters): ")
    if getpass("Repeat password: ") != password:
        raise ValueError("Passwords differ")
    settings = create_local(username, password, token_bytes(20))
    print(
        "Authenticator setup key (SHA-1, 6 digits, 30 seconds):",
        settings["secret"],
        file=sys.stderr,
    )
    if not LocalCredentials(settings).verify(
        username, password, getpass("Current code: ")
    ):
        raise ValueError("Invalid verification")
    record = dict(
        mode="local",
        tenant=tenant,
        workspace=workspace,
        operator=operator,
        role=role,
        settings=settings,
    )
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as out:
        json.dump(record, out)
        out.flush()
        os.fsync(fd)


class Identity:
    """One process, one principal. Subcomponents synchronize all mutable state."""

    def __init__(self, data: StudioData, config: dict[str, Any]) -> None:
        pins = dict(
            tenant=data._tenant,
            workspace=data._workspace,
            operator=data._operator.user,
            role=data.role,
        )
        if (
            set(config) != set(pins) | {"settings", "mode"}
            or any(config[k] != v for k, v in pins.items())
            or config["mode"] not in ("local", "oidc")
            or not isinstance(config["settings"], dict)
        ):
            raise ValueError("Invalid identity binding")
        self.source = data
        self.mode = config["mode"]
        self.provider = (
            LocalCredentials(config["settings"])
            if self.mode == "local"
            else OIDC(config["settings"])
        )
        self.sessions = Sessions()
        self.starts = Attempts()
        self.finishes = Attempts()

    def authenticate(
        self, path: str, origin: str, body: dict[str, Any]
    ) -> tuple[int, dict[str, str]]:
        if not all(isinstance(v, str) for v in body.values()):
            raise ValueError
        if isinstance(self.provider, LocalCredentials):
            if path != "/auth/login" or set(body) != {"username", "password", "code"}:
                raise ValueError
            if not self.starts.allow():
                return 429, {}
            ok = self.provider.verify(**body)
        elif path == "/auth/start" and set(body) == {"binding"}:
            if not self.starts.allow():
                return 429, {}
            return 200, {"url": self.provider.begin(origin, body["binding"])}
        elif path == "/auth/finish" and set(body) == {"binding", "code", "state"}:
            if not self.finishes.allow():
                return 429, {}
            ok = self.provider.finish(origin, **body)
        else:
            raise ValueError
        if not ok:
            return 403, {}
        return 200, {"token": self.sessions.issue()}


def load_identity(path: Path, data: StudioData) -> Identity:
    """Read the same descriptor we inspect. Reject links, FIFOs and shared files."""
    if os.name != "posix":
        raise ValueError("Protected identity files require a POSIX host")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(fd)
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.geteuid()
            or info.st_nlink != 1
            or info.st_mode & 0o077
        ):
            raise ValueError("Use an operator-owned private file")
        raw = stream.read(65537)
    if len(raw) > 65536:
        raise ValueError("Oversized identity file")
    return Identity(data, decode_object(raw, max_depth=3))
