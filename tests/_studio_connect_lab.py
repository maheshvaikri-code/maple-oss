"""Disposable single-process Connect fixture. No host manager can be supplied."""

from __future__ import annotations

from pathlib import Path
from secrets import token_hex
from threading import RLock
from typing import Any

from maple.connect import (
    CredentialStore,
    DistributedConnectorManager,
    Operation,
    SQLiteControlStore,
)
from tools._studio_directory import Conflict
from tools._studio_distributed_connect import Distributed

_NAME = "studio_lab.lookup"
_ALIAS = "synthetic-binding"


def _unreachable(*_: object) -> None:
    raise AssertionError("No lab execution")


class _LabView(Distributed):
    def __init__(
        self,
        tenant: str,
        workspace: str,
        manager: DistributedConnectorManager,
        credentials: CredentialStore,
    ):
        super().__init__(tenant, workspace, manager, credentials, {_NAME: _ALIAS})
        self.lock = RLock()
        self.version = token_hex(16)

    def report(self, tenant: str, workspace: str) -> dict[str, Any]:
        with self.lock:
            return dict(
                super().report(tenant, workspace), lab=True, version=self.version
            )


class _Lab:
    def __init__(self, tenant: str, workspace: str, directory: Path):
        store = SQLiteControlStore(directory / ("connect-" + token_hex(16)))
        store.initialize()
        manager = DistributedConnectorManager(tenant, store, audit=_unreachable)
        operation = Operation(
            _NAME, "Synthetic lookup", ("id",), _unreachable, credential=_ALIAS
        )
        self._expected = manager.install(
            operation, {}, deployment="lab", allow_custom=True
        )
        self._credentials = CredentialStore()
        self._credentials.rotate(tenant, _ALIAS, token_hex(32))
        self.binding = _LabView(tenant, workspace, manager, self._credentials)

    def change(
        self, tenant: str, workspace: str, body: dict[str, Any]
    ) -> dict[str, bool]:
        if (
            type(body) is not dict
            or body.keys() != {"action", "version", "confirm"}
            or body["confirm"] is not True
            or type(body["version"]) is not str
            or body["action"] not in ("enable", "disable", "rotate", "revoke")
        ):
            raise ValueError("Invalid lab action")
        with self.binding.lock:
            row = self.binding.report(tenant, workspace)["operations"][0]
            action = body["action"]
            if (
                body["version"] != self.binding.version
                or action == ("enable" if row["enabled"] else "disable")
                or (action == "revoke" and row["credential"]["kind"] == "missing")
            ):
                raise Conflict("Refresh the lab connector")
            # Consume the version even if a write loses its acknowledgement.
            self.binding.version = token_hex(16)
            if action == "rotate":
                self._credentials.rotate(tenant, _ALIAS, token_hex(32))
            elif action == "revoke":
                self._credentials.revoke(tenant, _ALIAS)
            else:
                self._expected = self.binding.manager.set_enabled(
                    _NAME, action == "enable", expected=self._expected
                )
            return {"recorded": True}


def lab_connect(tenant: str, workspace: str, directory: Path) -> _Lab:
    return _Lab(tenant, workspace, directory)
