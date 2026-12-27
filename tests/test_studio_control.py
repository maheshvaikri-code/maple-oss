"""Managed Studio control boundaries over loopback HTTP."""

from __future__ import annotations

import json
import os
from pathlib import Path
from unittest.mock import patch

import pytest

from tests.test_directory_boundary import account, change, config, serving
from tests.test_studio_control_metrics import RULES, sample
from tests.test_studio_identity import call, source
from tools._studio_control import Control
from tools._studio_directory import Directory
from tools._studio_identity import Identity
from tools.management_studio import StudioServer

RULE_MAP = json.dumps({"east": RULES, "west": RULES})


def _directory(root: Path, tenant: str) -> Directory | None:
    path = root / "directory"
    if os.name != "posix":
        with pytest.raises(ValueError, match="requires POSIX permissions"):
            Directory(path, tenant, create=True)
        assert not list(root.iterdir())
        return None
    return Directory(path, tenant, create=True)


def test_control_config(tmp_path: Path) -> None:
    tmp_path.chmod(0o700)
    data = source()
    cfg, _ = config(data)
    path = tmp_path / "journal"
    with pytest.raises(ValueError):
        Control(path, "east", RULE_MAP, Identity(data, cfg))
    directory = _directory(tmp_path, data._tenant)
    if directory is None:
        return
    cfg["member"] = account(directory)[0]
    identity = Identity(data, cfg, directory=directory)
    for raw in [
        "{}",
        '{"east":{},"east":{}}',
        RULE_MAP.replace('"queue": 3', '"queue": false'),
        json.dumps({"east": None}),
    ]:
        with pytest.raises(ValueError):
            Control(path, "east", raw, identity)
    with pytest.raises(ValueError):
        Control(path, "north", RULE_MAP, identity)
    assert not path.exists()
    Control(path, "east", RULE_MAP, identity)
    with pytest.raises(ValueError):
        Control(
            path,
            "east",
            json.dumps({"east": dict(RULES, errors=9), "west": RULES}),
            identity,
        )


@pytest.mark.parametrize("readonly", [True, False])
def test_control_boundary(tmp_path: Path, readonly: bool) -> None:
    tmp_path.chmod(0o700)
    data = source()
    directory = _directory(tmp_path, data._tenant)
    if directory is None:
        return
    member, rid = account(directory)
    if readonly:
        change(directory, "access", id=rid, access="read")
    with patch("tools._studio_auth.time.time", return_value=12345678):
        cfg, fields = config(data)
        cfg["member"] = member
        identity = Identity(data, cfg, directory=directory)
        control = Control(tmp_path / "journal", "east", RULE_MAP, identity)
        host = StudioServer(data, identity=identity, control=control)
        with serving(host):
            url = "/api/control"
            assert call(host, url, {})[0] == 403
            token = call(host, "/auth/login", fields)[1]["token"]
            assert call(host, url, {}, token, "https://invalid.example")[0] == 403
            assert call(host, url, {"cluster": "west"}, token)[0] in (400, 403)
            assert call(host, url, {"op": "request", "cluster": "west"}, token)[0] in (
                400,
                403,
            )
            data.operations.assert_not_called()
            data.operations.return_value = dict(
                sample(), at=12345678000, trace_secret="must-not-escape"
            )
            status, reply = call(host, url, {}, token)
            assert status == 200 and reply["local"] == "east"
            assert reply["clusters"][1]["latest"] is None
            assert "must-not-escape" not in json.dumps(reply)
            assert call(host, url, {"op": "request"}, token)[0] == (
                403 if readonly else 200
            )
            if not readonly:
                pending = call(host, url, {}, token)[1]["clusters"][0]["pending"]
                assert (
                    call(host, url, {"op": "approve", "id": pending["id"]}, token)[0]
                    == 403
                )
                assert call(host, url, {"op": "request"}, token)[0] in (400, 409)
            change(directory, "active", id=member, active=False)
            assert call(host, url, {}, token)[0] == 403
            assert call(host, url, {"op": "request"}, token)[0] == 403


def test_fleet_requires_complete_managed_configuration(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from tools.management_studio import main

    args = [
        "studio",
        "--tenant",
        "northstar",
        "--workspace",
        "procurement",
        "--role",
        "author",
        "--control-journal",
        "fleet.db",
    ]
    for extra in [[], ["--cluster", "east", "--control-rules", RULE_MAP]]:
        monkeypatch.setattr("sys.argv", args + extra)
        with pytest.raises(SystemExit) as exc:
            main()
        assert exc.value.code == 2
        assert "Control Center requires" in capsys.readouterr().err


def test_scheduler_commands_require_managed_role(tmp_path: Path) -> None:
    from unittest.mock import Mock

    from tools._studio_pg_scheduler import PgLedger

    tmp_path.chmod(0o700)
    data = source()
    directory = _directory(tmp_path, data._tenant)
    if directory is None:
        return
    member, _ = account(directory)
    with patch("tools._studio_auth.time.time", return_value=12345678):
        cfg, fields = config(data)
        cfg["member"] = member
        identity = Identity(data, cfg, directory=directory)
        control = Control(tmp_path / "journal", "east", RULE_MAP, identity)
        host = StudioServer(data, identity=identity, control=control)
        data.operations.return_value = dict(sample(), at=12345678000)
        with serving(host):
            token = call(host, "/auth/login", fields)[1]["token"]
            url = "/api/control"
            body = {"op": "pool_request", "version": 0}
            assert call(host, url, body, token)[0] == 400
            scheduler = Mock(spec=PgLedger)
            control.scheduler = scheduler
            for op in ("pool_approve", "pool_reject"):
                assert call(host, url, dict(body, op=op), token)[0] == 403
            for invalid in (dict(body, version=True), dict(body, tenant="foreign")):
                assert call(host, url, invalid, token)[0] == 400
            scheduler.command.assert_not_called()
            assert call(host, url, body, token)[0] == 200
            scheduler.command.assert_called_once_with("author", member, body)
            lifecycle = Mock()
            control.lifecycle = lifecycle
            for action in ("pause", "resume", "revoke", "rotate"):
                request = {"op": "life_" + action, "version": 2}
                assert call(host, url, dict(request, version=False), token)[0] == 400
                assert call(host, url, dict(request, token="never"), token)[0] == 400
                assert call(host, url, request, token)[0] == 200
                lifecycle.command.assert_called_once_with("author", member, request)
                lifecycle.reset_mock()
            for action in ("approve", "reject"):
                assert (
                    call(host, url, {"op": "life_" + action, "version": 3}, token)[0]
                    == 403
                )
            lifecycle.command.assert_not_called()
            change(directory, "active", id=member, active=False)
            assert call(host, url, body, token)[0] == 403
            assert scheduler.command.call_count == 1
            assert call(host, url, request, token)[0] == 403
            lifecycle.command.assert_not_called()
