"""End-to-end terminal operations against a disposable tenant writer."""

from __future__ import annotations

import json
import os
import secrets
from dataclasses import asdict, replace
from pathlib import Path
from time import time

import pytest

from maple.durable import Database
from maple.security._authority import PolicyAuthority
from maple.security._distributed_policy import DistributedPolicy
from maple.security._policy_watch import Snapshot
from maple.security.access_token import Identity
from maple.security.governance import AuditJournal, Grant, Rule
from tests.durable.test_policy_changes import _login
from tests.durable.test_policy_changes import db as policy_database
from tools import governance_console

pytestmark = [
    pytest.mark.durable,
    pytest.mark.skipif(
        os.getenv("MAPLE_TEST_POSTGRES") != "1", reason="requires isolated PostgreSQL"
    ),
]
db = policy_database


def test_console_review_and_offboarding(
    db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    author = _login(db, reviewer=False)
    reviewer = _login(db, reviewer=True)
    monkeypatch.setenv("MAPLE_PG_DATABASE", db.database)

    def run(login: Database, *args: str, code: int = 0) -> dict:
        monkeypatch.setenv("MAPLE_PG_USER", login.user)
        assert governance_console.main(["--tenant", "lab", "--json", *args]) == code
        output = capsys.readouterr()
        if code == 1:
            assert output.err and not output.out
            assert db.database not in output.err and "person" not in output.err
            return {}
        data = json.loads(output.out)
        assert isinstance(data, dict)
        return data

    initial = run(author, "snapshot")
    assert initial == dict(tenant="lab", version=1, grants=[], rules=[])
    now = int(time())
    grant = Grant("person", "cli", "reader", "ops", "internal", now + 600)
    rule = Rule("reader", "GET", ("v1", "jobs"), "jobs:read", "ops", "internal")
    draft = Snapshot("lab", 1, (grant, replace(grant, client_id="other")), (rule,))
    path = tmp_path / "draft.json"
    path.write_text(json.dumps(asdict(draft)))
    assert len(run(author, "diff", str(path))["grants_added"]) == 2
    change = run(author, "propose", str(path))["change"]
    pin = run(reviewer, "inspect", change)["confirmation"]
    run(author, "approve", change, "--confirm", pin, code=1)
    run(reviewer, "approve", change, "--confirm", "bad", code=1)
    assert run(reviewer, "approve", change, "--confirm", pin)["status"] == "approved"
    run(reviewer, "approve", change, "--confirm", pin, code=1)
    assert run(db, "dashboard", str(path), code=3)["drift"]
    path.write_text(json.dumps(asdict(replace(draft, version=2))))
    view = run(db, "dashboard", str(path))
    assert not view["drift"] and "person" not in str(view)
    run(author, "propose", str(path), code=1)
    runtime = DistributedPolicy(
        authority=PolicyAuthority(db, tenant="lab"),
        node="west",
        journal=AuditJournal(
            tmp_path / "journal",
            tenant="lab",
            key=secrets.token_bytes(32),
            retention_seconds=600,
        ),
        review=lambda _: None,
    )
    actor = Identity("lab", "person", "cli", "sample", (rule.scope,), now + 600)

    def admit() -> bool:
        return runtime.authorize(actor, rule.method, rule.path, rule.scope, record=True)

    assert admit()
    for decision in ("reject", "approve"):
        change = run(author, "offboard", "person")["change"]
        inspection = run(reviewer, "inspect", change)
        assert len(inspection["diff"]["grants_removed"]) == 2
        run(reviewer, decision, change, "--confirm", inspection["confirmation"])
        assert admit() == (decision == "reject")
    assert run(db, "dashboard", str(path), code=3)["nodes"] == {
        "west": {"allowed": 2, "denied": 1}
    }
    assert run(author, "snapshot")["grants"] == []
    run(author, "offboard", "person", code=1)


def test_watch_stops_on_first_drift(
    db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("MAPLE_PG_DATABASE", db.database)
    monkeypatch.setenv("NO_COLOR", "1")
    path = tmp_path / "baseline.json"
    path.write_text(json.dumps(asdict(Snapshot("lab", 1, (), ()))))
    authority = PolicyAuthority(db, tenant="lab")

    def publish(delay: int) -> None:
        assert delay == 1
        authority.publish(expected_version=1, grants=(), rules=())

    monkeypatch.setattr(governance_console, "sleep", publish)
    args = ["--tenant", "lab", "--json", "dashboard", str(path), "--samples"]
    assert governance_console.main(args + ["5"]) == 3
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [(row["version"], row["drift"]) for row in rows] == [(1, False), (2, True)]
    with pytest.raises(SystemExit) as exc:
        governance_console.main(args + ["0"])
    assert exc.value.code == 2
