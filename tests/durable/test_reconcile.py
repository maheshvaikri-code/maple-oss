"""Independent recovery receipts and exact workspace access on isolated PostgreSQL."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from typing import Any
from uuid import uuid4

import pytest

from maple.durable.client import DurableClient
from maple.durable.db import Database, DurableError
from maple.durable.exchange import Exchange, install_exchange
from maple.durable.reconcile import reconcile


def _batch(workspace: str, sender: str) -> dict[str, Any]:
    recipient = "maple_test_worker"
    grants = [
        (sender, "operator", ""),
        (sender, "submitter", ""),
        (sender, "worker", "continuity_mail"),
        (recipient, "worker", "continuity_mail"),
    ]
    return {
        "version": 1,
        "workspace": workspace,
        "cutover": "cut-1",
        "runs": [{"run_id": str(uuid4()), "principal": sender, "submission_key": "k"}],
        "mail": [
            {
                "request_id": str(uuid4()),
                "sender": sender,
                "recipient": recipient,
                "submission_key": "m",
                "replied": True,
            }
        ],
        "grants": [
            {"principal": p, "role": role, "capability": cap, "login": True}
            for p, role, cap in grants
        ],
    }


def _check(db: Database, batch: dict[str, Any]) -> tuple[str, ...]:
    data = json.dumps(batch).encode()
    return reconcile(
        db, batch["workspace"], data, expected_sha256=hashlib.sha256(data).hexdigest()
    )


def test_invalid_before_connection() -> None:
    db = Database("offline", "test")
    batch = _batch("demo", "client")
    data = json.dumps(batch).encode()
    with pytest.raises(DurableError, match="UNTRUSTED"):
        reconcile(db, "demo", data, expected_sha256="0" * 64)
    for invalid in (
        b"",
        b"[" * 2000,
        b"\xff",
        b" " * 1048577,
        b'{"version":1,' + data[1:],
    ):
        with pytest.raises(DurableError, match="EVIDENCE"):
            reconcile(
                db, "demo", invalid, expected_sha256=hashlib.sha256(invalid).hexdigest()
            )
    with pytest.raises(DurableError, match="INVALID_EVIDENCE"):
        reconcile(db, "other", data, expected_sha256=hashlib.sha256(data).hexdigest())
    patch: dict[str, Any]
    for patch in (
        {"version": True},
        {"cutover": ""},
        {"unknown": 1},
        {"runs": [], "mail": []},
        {"grants": []},
        {"mail": None},
        {"grants": batch["grants"] * 2},
        {"runs": batch["runs"] * 2},
        {"mail": batch["mail"] * 2},
    ):
        with pytest.raises(DurableError, match="INVALID_EVIDENCE"):
            _check(db, {**batch, **patch})


@pytest.mark.parametrize(
    "category,field,value",
    [
        ("runs", "run_id", "bad"),
        ("runs", "submission_key", "\x00"),
        ("mail", "replied", 1),
        ("mail", "sender", "maple_test_worker"),
        ("mail", "submission_key", "?"),
        ("grants", "login", 1),
        ("grants", "role", "worker"),
        ("grants", "principal", "bad user"),
    ],
)
def test_bad_row(category: str, field: str, value: object) -> None:
    batch = _batch("demo", "client")
    batch[category][0][field] = value
    with pytest.raises(DurableError, match="INVALID_EVIDENCE"):
        _check(Database("offline", "test"), batch)


@pytest.mark.durable
def test_cutover(durable_db: Database) -> None:
    db = durable_db
    install_exchange(db)
    ws = uuid4().hex
    batch = _batch(ws, db.user)
    with pytest.raises(DurableError, match="FORBIDDEN"):
        _check(db, batch)
    for row in batch["grants"]:
        db.grant(row["principal"], ws, row["role"], row["capability"])
    assert _check(db, batch) == ("mail", "replies", "runs")
    plan = [[{"name": "echo", "policy": "pure"}]]
    db.define(ws, "echo", "1", plan)
    client = DurableClient(db, ws)
    batch["runs"][0]["run_id"] = client.submit("k", "echo", "1", None, plan)["run_id"]
    client.submit("extra", "echo", "1", None, plan)
    recipient = batch["mail"][0]["recipient"]
    request = Exchange(db, ws).submit("m", recipient, None)
    batch["mail"][0]["request_id"] = request
    assert _check(db, batch) == ("replies",)
    Exchange(replace(db, user=recipient), ws).reply(request, None)
    assert _check(db, batch) == ()
    assert _check(db, {**batch, "runs": []}) == ()
    assert _check(db, {**batch, "mail": []}) == ()
    batch["mail"][0]["replied"] = False
    assert _check(db, batch) == ()
    batch["mail"][0]["recipient"] = "other"
    batch["runs"][0]["submission_key"] = "different"
    batch["grants"][0]["login"] = False
    with pytest.raises(DurableError, match="INVALID_EVIDENCE"):
        _check(db, batch)
    batch["grants"][0]["login"] = True
    batch["grants"][-1]["login"] = False
    assert _check(db, batch) == ("grants", "mail", "runs")
    batch["grants"][-1]["login"] = True
    db.grant("maple_test_client", ws, "operator")
    assert _check(db, batch) == ("grants", "mail", "runs")
    with pytest.raises(DurableError, match="FORBIDDEN"):
        _check(replace(db, user="maple_test_client"), batch)
