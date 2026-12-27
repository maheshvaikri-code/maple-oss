"""The worker roster comes exclusively from private operator configuration."""

from __future__ import annotations

import json
import os
from pathlib import Path
from unittest.mock import patch

import pytest

from tools._studio_workers import workers

ENTRY = dict(user="worker", address="127.0.0.1", port=2222)


@pytest.fixture
def roster(tmp_path: Path) -> Path:
    tmp_path.chmod(0o700)
    for name, data in (
        ("identity", "test"),
        ("known_hosts", "east ssh-ed25519 test"),
        ("hosts.json", json.dumps(dict(east=ENTRY))),
    ):
        path = tmp_path / name
        path.touch(mode=0o600)
        path.write_text(data)
    return tmp_path


@pytest.mark.parametrize(
    "bad",
    [
        dict(port=True),
        dict(port=0),
        dict(port=65536),
        dict(user="root"),
        dict(user="-F"),
        dict(address="host;echo"),
        dict(option="extra"),
    ],
)
def test_invalid_roster(roster: Path, bad: dict) -> None:
    (roster / "hosts.json").write_text(json.dumps(dict(east={**ENTRY, **bad})))
    with patch("subprocess.Popen") as launch:
        with pytest.raises(ValueError), workers(roster, ["east"]):
            pytest.fail("invalid roster accepted")
        launch.assert_not_called()


def test_private_files_and_pins(roster: Path) -> None:
    with pytest.raises(ValueError), workers(roster, ["west"]):
        pytest.fail("wrong roster")
    (roster / "identity").chmod(0o640)
    with pytest.raises(ValueError), workers(roster, ["east"]):
        pytest.fail("readable by group")
    (roster / "identity").chmod(0o600)
    (roster / "known_hosts").write_text("* ssh-ed25519 test")
    with pytest.raises(ValueError), workers(roster, ["east"]):
        pytest.fail("wildcard host key")


def test_launch_only_after_admission(roster: Path) -> None:
    if os.name != "posix":
        with patch("subprocess.Popen") as launch, patch(
            "tools._studio_workers._private"
        ) as inspect:
            with pytest.raises(ValueError, match="absolute private worker directory"):
                with workers(roster, ["east"]):
                    pytest.fail("Windows roster accepted")
            inspect.assert_not_called()
            launch.assert_not_called()
        return
    with patch("subprocess.Popen") as launch, patch(
        "tools._studio_workers.Channel"
    ) as channel:
        channel.return_value.return_value = True
        with workers(roster, ["east"]) as execute:
            assert not execute("west", "double", 10)
            launch.assert_not_called()
            assert execute("east", "double", 10)
            assert execute("east", "square", 10)
        launch.assert_called_once()
        args = launch.call_args.args[0]
        assert args[0] == "/usr/bin/ssh" and args[-2] == "worker@127.0.0.1"
        assert "-oStrictHostKeyChecking=yes" in args and "-oHostKeyAlias=east" in args
        assert "-oForwardAgent=no" in args and "-oIdentityAgent=none" in args
        assert launch.call_args.kwargs["env"] == {"PATH": "/usr/bin:/bin"}
        launch.return_value.wait.assert_called_once_with(timeout=2)
