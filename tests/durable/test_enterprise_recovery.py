"""A matched snapshot can still be behind the independent cutover record."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path

import pytest

from maple.durable.audit import Event, seal, verify
from maple.durable.client import DurableClient
from maple.durable.coordination import install_coordination
from maple.durable.evidence import capture, compare
from maple.durable.exchange import install_exchange
from maple.durable.reconcile import reconcile
from maple.durable.succession import install_succession


@pytest.mark.durable
@pytest.mark.skipif(
    os.getenv("MAPLE_TEST_HARNESS_DRILL") != "1",
    reason="requires disposable PostgreSQL 17 instances",
)
def test_matched_backup_missing_later_admission() -> None:
    from tools.durable_restore_drill import _PLAN, _command, _server

    with tempfile.TemporaryDirectory(prefix="cutover-", dir="/tmp") as directory:
        source, backup = Path(directory) / "source", Path(directory) / "backup"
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
        with _server(source) as db:
            db.install()
            install_coordination(db)
            install_succession(db)
            install_exchange(db)
            db.grant("owner", "lab", "operator")
            db.define("lab", "echo", "1", _PLAN)
            original = capture(db, "lab")
            old_pin = hashlib.sha256(original).hexdigest()
        shutil.copytree(source, backup)

        with _server(source) as db:
            db.grant("owner", "lab", "submitter")
            event = Event(1, 100, "admin", "grant", "owner", "allowed")
            batch, anchor = seal("lab", "cut2", (event,))
            client = DurableClient(db, "lab")
            receipt = client.submit("late", "echo", "1", None, _PLAN)
            # Construct from the client response and policy, never candidate SQL.
            record = json.dumps(
                {
                    "version": 1,
                    "workspace": "lab",
                    "cutover": "cut2",
                    "runs": [
                        {
                            "run_id": receipt["run_id"],
                            "principal": "owner",
                            "submission_key": "late",
                        }
                    ],
                    "mail": [],
                    "grants": [
                        {
                            "principal": "owner",
                            "role": role,
                            "capability": "",
                            "login": True,
                        }
                        for role in ("operator", "submitter")
                    ],
                }
            ).encode()
            pin = hashlib.sha256(record).hexdigest()
            assert reconcile(db, "lab", record, expected_sha256=pin) == ()

        with _server(backup) as restored:
            assert compare(restored, "lab", original, expected_sha256=old_pin) == ()
            assert verify(batch, anchor) == (event,)
            assert reconcile(restored, "lab", record, expected_sha256=pin) == (
                "grants",
                "runs",
            )
            assert capture(restored, "lab") == original
