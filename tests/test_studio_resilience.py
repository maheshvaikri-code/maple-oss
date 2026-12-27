"""Native directory service and maintenance commands on a disposable cluster."""

from __future__ import annotations

import json
import os
import secrets
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from maple.durable.db import Database
from tests.test_studio_shared import cluster as cluster
from tests.test_studio_shared import config
from tools._studio_auth import create_local
from tools._studio_custody import Custody
from tools._studio_identity import Admin, load_identity
from tools.studio_directory import main

pytestmark = pytest.mark.skipif(
    os.name != "posix" or sys.version_info < (3, 11),
    reason="Native Studio requires POSIX and Python 3.11+",
)


def test_admin_lifecycle(
    tmp_path: Path, cluster: Database, capsys: pytest.CaptureFixture[str]
) -> None:
    cfg = config(tmp_path / "cfg", cluster)
    new = config(tmp_path / "next", cluster)
    profile = tmp_path / "actor"
    archive = tmp_path / "audit"

    def run(*args: str, path: Path = cfg, witness: str = "") -> str:
        with patch.object(
            sys,
            "argv",
            ["studio", "--tenant", "lab", "--native-directory", str(path), *args],
        ), patch("builtins.input", return_value=witness):
            main()
        return capsys.readouterr().out.strip()

    run("init")
    actor = "admin:responder"
    settings = create_local("responder", secrets.token_hex(16), secrets.token_bytes(20))
    profile.touch(mode=0o600)
    profile.write_text(
        json.dumps(
            dict(
                mode="local",
                tenant="lab",
                workspace="Directory",
                operator="admin",
                role="administrator",
                settings=settings,
            )
        )
    )
    with pytest.raises(ValueError):
        load_identity(profile, Admin(Custody(cfg, "lab")))
    with patch("tools.studio_directory.enroll", return_value=settings):
        run(
            "enroll",
            "--username",
            "responder",
            "--identity",
            str(profile),
            "--emergency-minutes",
            "10",
        )
    admin = Admin(Custody(cfg, "lab"))
    identity = load_identity(profile, admin)
    assert admin.snapshot()["emergencyUntil"] > 0
    token = identity.sessions.issue()
    assert identity.authorize(token, touch=True, logout=False) == "administrator"
    run("revoke-admin", "--username", "responder")
    assert not identity.authorize(token, touch=True, logout=False)
    with pytest.raises(ValueError):
        admin.snapshot()
    witness = run("archive", "--file", str(archive))
    run("verify-archive", "--file", str(archive), witness=witness)
    run("verify-history", witness=witness)
    with pytest.raises(SystemExit):
        run("reset-recovery", "--isolated-restored-copy", witness="wrong")
    run("verify-history", witness=witness)
    run("reset-recovery", "--isolated-restored-copy", witness=witness)
    with pytest.raises(SystemExit):
        run("reset-recovery", "--isolated-restored-copy", witness=witness)
    capsys.readouterr()
    run("rotate", "--new-config", str(new))
    with pytest.raises(SystemExit):
        run("verify-history", witness=witness)
    run("verify-archive", "--file", str(archive), witness=witness)
    assert Custody(new, "lab").snapshot()["audit"][0]["action"] == "rotate"
