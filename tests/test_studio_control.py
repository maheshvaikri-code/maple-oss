"""Managed Studio control boundaries over loopback HTTP."""

from __future__ import annotations

import json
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


def test_control_config(tmp_path: Path) -> None:
    tmp_path.chmod(0o700)
    data = source()
    cfg, _ = config(data)
    path = tmp_path / "journal"
    with pytest.raises(ValueError):
        Control(path, "east", RULE_MAP, Identity(data, cfg))
    directory = Directory(tmp_path / "directory", data._tenant, create=True)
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
    directory = Directory(tmp_path / "directory", data._tenant, create=True)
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
