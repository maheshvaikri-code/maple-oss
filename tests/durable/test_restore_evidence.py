"""Compare one cold copy with two independently pinned source snapshots."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest

from maple.durable._inventory import inventory
from maple.durable.coordination import Coordination, Entry, install_coordination
from maple.durable.db import Database, DurableError
from maple.durable.evidence import capture, compare
from maple.durable.exchange import Exchange, install_exchange
from maple.durable.succession import (
    Succession,
    configure_successor,
    install_succession,
)

pytestmark = pytest.mark.durable
_WS = "restore-lab"
_FIRST = "former_assignee"
_NEXT = "new_assignee"
_KEY = "private-checkpoint"
_BODY = "private-payload"
_REPLY = "private-reply"


def _seed(owner: Database) -> str:
    owner.install()
    install_coordination(owner)
    install_succession(owner)
    install_exchange(owner)
    with owner._transaction() as cur:
        cur.execute("CREATE ROLE former_assignee LOGIN")
        cur.execute("CREATE ROLE new_assignee LOGIN")
    owner.grant(owner.user, _WS, "operator")
    for user in (_FIRST, _NEXT):
        owner.grant(user, _WS, "worker", "coordination")
        owner.grant(user, _WS, "worker", "continuity_mail")
    first = replace(owner, user=_FIRST)
    Coordination(first, _WS).checkpoint(_KEY, _BODY, expected=0)
    configure_successor(owner, _WS, _KEY, _FIRST, _NEXT)
    return Exchange(first, _WS).submit(_KEY, _NEXT, _BODY)


def _advance(owner: Database, receipt: str) -> None:
    # Revoke coordination while keeping both the grant and mail counts fixed.
    with owner._transaction() as cur:
        cur.execute(
            "UPDATE maple_v1.grants SET capability='retired' "
            "WHERE principal=%s AND workspace=%s AND role_name='worker' "
            "AND capability='coordination'",
            (_FIRST, _WS),
        )
        assert cur.rowcount == 1
    first = replace(owner, user=_FIRST)
    second = replace(owner, user=_NEXT)
    with pytest.raises(DurableError, match="FORBIDDEN"):
        Coordination(first, _WS).work(_KEY)
    assert Succession(second, _WS).recover() == [_KEY]
    assert Coordination(second, _WS).work(_KEY) == Entry(2, _BODY, _NEXT)
    Exchange(second, _WS).reply(receipt, _REPLY)
    assert Exchange(first, _WS).status(receipt).result == _REPLY


def _cli(db: Database, receipt: str, code: int, *args: str) -> bytes:
    assert db.unix_sock
    result = subprocess.run(
        [sys.executable, "-m", "maple.durable.evidence", *args],
        env={
            "PATH": os.environ["PATH"],
            "MAPLE_PG_USER": db.user,
            "MAPLE_PG_DATABASE": db.database,
            "MAPLE_PG_SOCKET": db.unix_sock,
            "MAPLE_PG_PASSWORD": "private-canary",
        },
        capture_output=True,
        timeout=30,
    )
    output = result.stdout + result.stderr
    for value in (
        _FIRST,
        _NEXT,
        _KEY,
        _BODY,
        _REPLY,
        receipt,
        db.unix_sock,
        "private-canary",
        "Traceback",
    ):
        assert value.encode() not in output
    assert result.returncode == code, output
    if code == 2:
        assert not result.stdout and result.stderr
    else:
        assert not result.stderr
    return result.stdout


def _reference(db: Database, receipt: str, path: Path) -> str:
    data = _cli(db, receipt, 0, "capture", _WS)
    assert data == capture(db, _WS)
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def _check_copy(
    db: Database, receipt: str, path: Path, pin: str, changes: tuple[str, ...]
) -> None:
    assert compare(db, _WS, path.read_bytes(), expected_sha256=pin) == changes
    output = _cli(
        db, receipt, int(bool(changes)), "compare", _WS, str(path), "--sha256", pin
    )
    assert json.loads(output) == {"matched": not changes, "changed": list(changes)}


@pytest.fixture
def lab() -> Iterator[Path]:
    # Keep Unix socket paths short, including on macOS.
    with tempfile.TemporaryDirectory(prefix="maple-evidence-", dir="/tmp") as root:
        yield Path(root)


@pytest.mark.skipif(
    os.getenv("MAPLE_TEST_HARNESS_DRILL") != "1",
    reason="requires private PostgreSQL 17 binaries",
)
def test_cold_restore_detects_revocation_reassignment_and_reply(lab: Path) -> None:
    from tools.durable_restore_drill import _command, _server

    source, restored = lab / "source", lab / "restored"
    before, after = lab / "before.json", lab / "after.json"
    _command(
        "initdb",
        "-D",
        str(source),
        "-U",
        "owner",
        "-E",
        "UTF8",
        "--auth-local=trust",
        "--auth-host=reject",
        "-c",
        "listen_addresses=",
        "-c",
        "unix_socket_directories=.",
        "-c",
        "port=5432",
    )
    assert (source / "PG_VERSION").read_text().strip() == "17"
    with _server(source) as owner:
        receipt = _seed(owner)
        early = inventory(owner, _WS)
        early_pin = _reference(owner, receipt, before)

    assert not (source / "postmaster.pid").exists()
    shutil.copytree(source, restored)
    with _server(restored) as copy:
        _check_copy(copy, receipt, before, early_pin, ())

    assert not (restored / "postmaster.pid").exists()
    with _server(source) as owner:
        _advance(owner, receipt)
        late = inventory(owner, _WS)
        for category in ("grants", "mail"):
            assert early[category][0] == late[category][0] > 0
            assert early[category][1] != late[category][1]
        late_pin = _reference(owner, receipt, after)

    assert not (source / "postmaster.pid").exists()
    with _server(restored) as copy:
        changes = ("coordination", "grants", "mail")
        _check_copy(copy, receipt, after, late_pin, changes)
        _cli(copy, receipt, 2, "compare", _WS, str(before), "--sha256", late_pin)
        # Neither the mismatch nor the rejected pin should repair the copy.
        assert capture(copy, _WS) == before.read_bytes()
