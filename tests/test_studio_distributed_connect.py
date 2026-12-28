"""Studio observes host control state, and can change only a synthetic fixture."""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from maple.connect import (
    CredentialStore,
    DistributedConnectorManager,
    OAuthToken,
    Operation,
    SQLiteControlStore,
)
from tests._studio_connect_lab import lab_connect
from tools._studio_directory import Conflict
from tools._studio_distributed_connect import Distributed

_SCOPE = ("org", "project")


def test_observe_peer_without_execution(tmp_path: Path) -> None:
    store = SQLiteControlStore(tmp_path / "store")
    store.initialize()
    forbidden = Mock(side_effect=AssertionError)
    writer = DistributedConnectorManager("org", store, audit=forbidden)
    peer = DistributedConnectorManager("org", store, audit=forbidden, resolve=forbidden)
    op = Operation(
        "custom.read",
        "private-contract",
        ("id",),
        forbidden,
        credential="private-alias",
    )
    version = writer.install(
        op,
        {"private-actor": {"id": ["private-target"]}},
        deployment="private-build",
        allow_custom=True,
    )
    credentials = CredentialStore()
    credentials.oauth(
        "org",
        "private-alias",
        OAuthToken("private-access", "private-refresh", 10),
        forbidden,
    )
    aliases = {op.name: "private-alias"}
    view = Distributed(*_SCOPE, peer, credentials, aliases)
    aliases.clear()
    assert not hasattr(view, "change")
    with pytest.raises(ValueError):
        Distributed("other", "project", peer)
    for scope in (("other", "project"), ("org", "other")):
        with pytest.raises(ValueError):
            view.report(*scope)
    report = view.report(*_SCOPE)
    assert "private" not in json.dumps(report) and version not in json.dumps(report)
    row = report["operations"][0]
    assert not row["attached"] and row["enabled"] and row["actors"] == 1
    assert row["credential"] == dict(kind="oauth", refreshing=False, expires_at=10)
    writer.set_enabled(op.name, False, expected=version)
    credentials.revoke("org", "private-alias")
    row = view.report(*_SCOPE)["operations"][0]
    assert (
        not row["enabled"]
        and row["revision"] == 2
        and row["credential"]["kind"] == "missing"
    )
    with patch.object(
        peer, "report", return_value={"operations": writer.report()["operations"] * 129}
    ):
        limited = Distributed(*_SCOPE, peer).report(*_SCOPE)
        assert limited["truncated"] and len(limited["operations"]) == 128
        assert limited["operations"][0]["credential"] is None
    forbidden.assert_not_called()


def test_lab_lifecycle(tmp_path: Path) -> None:
    lab = lab_connect(*_SCOPE, tmp_path)
    for action, enabled, kind in [
        ("disable", False, "static"),
        ("enable", True, "static"),
        ("rotate", True, "static"),
        ("revoke", True, "missing"),
        ("rotate", True, "static"),
    ]:
        version = lab.binding.report(*_SCOPE)["version"]
        body = dict(action=action, version=version, confirm=True)
        assert lab.change(*_SCOPE, body) == {"recorded": True}
        with pytest.raises(Conflict):
            lab.change(*_SCOPE, body)
        row = lab.binding.report(*_SCOPE)["operations"][0]
        assert row["enabled"] is enabled and row["credential"]["kind"] == kind


def test_lab_scope_confirmation_and_race(tmp_path: Path) -> None:
    lab = lab_connect(*_SCOPE, tmp_path)
    before = lab.binding.report(*_SCOPE)
    body = dict(action="rotate", version=before["version"], confirm=True)
    for scope in (("org", "other"), ("other", "project")):
        with pytest.raises(ValueError):
            lab.change(*scope, body)
    for bad in (
        {"confirm": 1},
        {"confirm": False},
        {"action": "call"},
        {"secret": "x"},
        {"alias": "x"},
        {"operation": "other"},
    ):
        with pytest.raises(ValueError):
            lab.change(*_SCOPE, {**body, **bad})
    assert lab.binding.report(*_SCOPE) == before

    def rotate(_: int) -> bool:
        try:
            return lab.change(*_SCOPE, body)["recorded"]
        except Conflict:
            return False

    with ThreadPoolExecutor(4) as pool:
        assert sum(pool.map(rotate, range(4))) == 1
