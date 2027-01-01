"""Private Studio account provisioning and process-local authorization."""

from __future__ import annotations

import json
import logging
import os
import re
import stat
import sys
from getpass import getpass
from pathlib import Path
from secrets import token_bytes
from threading import Lock
from typing import Any

from maple._http_contract import decode_object
from tools._studio_auth import Attempts, LocalCredentials, Sessions, create_local
from tools._studio_custody import Custody
from tools._studio_data import StudioData
from tools._studio_directory import Directory
from tools._studio_graph_runtime import ReleaseDesk
from tools._studio_oidc import OIDC


def enroll(
    path: Path, username: str, tenant: str, workspace: str, operator: str, role: str
) -> dict[str, str]:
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
    return settings


class Admin:
    """Administrative projection with no database credentials or policy actions."""

    role = "administrator"
    _workspace = "Directory"

    def __init__(self, directory: Directory) -> None:
        self.directory = directory
        self.actor = "admin"
        self._tenant = directory.tenant

    def snapshot(self) -> dict[str, Any]:
        data = self.directory.snapshot()
        if self.directory.shared:
            data["administrator"] = self.actor
            if isinstance(self.directory, Custody) and self.directory.emergency:
                data["emergencyUntil"] = self.directory.emergency_until
                data["approvals"] = []
        return dict(data, role=self.role, workspace=self._workspace)


class Identity:
    """One process, one principal. Subcomponents synchronize all mutable state."""

    def __init__(
        self,
        data: StudioData | Admin | ReleaseDesk,
        config: dict[str, Any],
        *,
        directory: Directory | None = None,
    ) -> None:
        self._lock = Lock()
        self._sid = ""
        self.directory = directory
        self.member = ""
        if directory is not None:
            if (
                isinstance(data, (Admin, ReleaseDesk))
                or directory.tenant != data._tenant
            ):
                raise ValueError("Invalid directory scope")
            config = config.copy()
            self.member = config.pop("member", "")
            if not isinstance(self.member, str) or not re.fullmatch(
                "[0-9a-f]{32}", self.member
            ):
                raise ValueError("Managed profile requires a directory member")
        pins = dict(
            tenant=data._tenant,
            workspace=data._workspace,
            operator="admin" if isinstance(data, Admin) else data._operator.user,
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
        if isinstance(data, Admin) and data.directory.shared:
            if not isinstance(self.provider, LocalCredentials) or data.actor != "admin":
                raise ValueError("Use a dedicated administrator with local MFA")
            data.actor = "admin:" + self.provider.username.lower()
            if isinstance(data.directory, Custody):
                data.directory.bind_admin(data.actor, config["settings"])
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
        with self._lock:
            data = self.source
            if isinstance(data, Admin):
                data.directory.event(data.actor, "login" if ok else "denied", "admin")
            elif self.directory:
                if ok:
                    try:
                        self._close()
                        self._sid = self.directory.open_session(
                            self.member, data._workspace, data._operator.user, data.role
                        )
                    except ValueError:
                        ok = False
                if not ok:
                    self.directory.event("operator", "denied", self.member)
            if not ok:
                return 403, {}
            return 200, {"token": self.sessions.issue()}

    def _close(self) -> None:
        if self.directory and self._sid:
            self.directory.close_session(self._sid)
            self._sid = ""

    def shutdown(self) -> None:
        with self._lock:
            try:
                self._close()
            except ValueError:
                logging.getLogger(__name__).warning(
                    "Studio stopped without directory cleanup"
                )

    def authorize(self, token: str, *, touch: bool, logout: bool) -> str:
        """Serialize local credential rotation with the shared session lookup."""
        with self._lock:
            if not self.sessions.valid(token, touch=touch):
                return ""
            try:
                if isinstance(self.source, Admin) and isinstance(
                    self.source.directory, Custody
                ):
                    self.source.directory.require_admin()
                access = (
                    self.directory.check(self._sid, touch=touch)
                    if self.directory
                    else self.source.role
                )
                if logout:
                    self.sessions.revoke(token)
                    self._close()
                    if isinstance(self.source, Admin):
                        self.source.directory.event(
                            self.source.actor, "logout", "admin"
                        )
                return access
            except ValueError:
                self.sessions.revoke(token)
                return ""


def load_identity(
    path: Path,
    data: StudioData | Admin | ReleaseDesk,
    *,
    directory: Directory | None = None,
) -> Identity:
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
    return Identity(data, decode_object(raw, max_depth=3), directory=directory)
