"""Studio integration using restricted logins in an isolated PostgreSQL lab."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, replace
from datetime import datetime
from typing import Any
from uuid import uuid4

import pytest

from maple.durable import Database, DurableError
from maple.durable.client import DurableClient
from maple.durable.registry import Registry
from maple.security._authority import PolicyAuthority
from maple.security._policy_watch import Snapshot
from tests.durable.test_policy_changes import _GRANTS, _RULES, _login
from tests.durable.test_policy_changes import db as policy_database
from tools._studio_data import StudioData

pytestmark = [
    pytest.mark.durable,
    pytest.mark.skipif(
        os.getenv("MAPLE_TEST_POSTGRES") != "1", reason="needs PostgreSQL lab"
    ),
]
db = policy_database


@pytest.fixture
def config(db: Database, durable_db: Database) -> dict[str, Any]:
    report = "report_" + uuid4().hex
    reader = "reader_" + uuid4().hex
    with db._transaction() as cur:
        cur.execute(f"""
            CREATE ROLE {report} LOGIN;
            GRANT USAGE ON SCHEMA maple_policy TO {report};
            GRANT SELECT(tenant,retention) ON maple_policy.state TO {report};
            GRANT SELECT(node,allowed,recorded) ON maple_policy.decisions TO {report};
            GRANT SELECT(id,author,base,approved,expires)
                ON maple_policy.changes TO {report};
            """)
    with durable_db._transaction() as cur:
        cur.execute(f"""
            CREATE ROLE {reader} LOGIN;
            GRANT USAGE ON SCHEMA maple_v1 TO {reader};
            GRANT SELECT(workspace,agent_id,capabilities,expires_at)
                ON maple_v1.agents TO {reader};
            GRANT SELECT(workspace,run_id,workflow,state,created_at)
                ON maple_v1.runs TO {reader};
            GRANT SELECT(run_id,name,stage,state,agent_id)
                ON maple_v1.tasks TO {reader};
            """)
    return dict(
        tenant="lab",
        workspace="studio-" + uuid4().hex,
        reporting=replace(db, user=report),
        runtime=replace(durable_db, user=reader),
    )


def _draft() -> dict[str, Any]:
    return dict(json.loads(json.dumps(asdict(Snapshot("lab", 1, _GRANTS, _RULES)))))


def test_studio_refuses_wrong_scope_and_role(
    config: dict[str, Any], db: Database
) -> None:
    operator = _login(db, reviewer=False)
    params: dict[str, Any] = dict(config, operator=operator, role="author")
    for invalid in (
        dict(role="owner"),
        dict(workspace="*"),
        dict(reporting=operator),
        dict(runtime=db),
        dict(reporting=config["runtime"]),
    ):
        with pytest.raises(ValueError):
            StudioData(**{**params, **invalid})
    for wrong in (dict(operator=db), dict(role="reviewer"), dict(tenant="elsewhere")):
        with pytest.raises(DurableError):
            StudioData(**{**params, **wrong}).snapshot()
    studio = StudioData(**params)
    draft = _draft()
    bad: dict[str, Any]
    for bad in (
        dict(version=True),
        dict(version=2),
        dict(tenant="other"),
        dict(extra=1),
        dict(rules=[], grants=[]),
        dict(grants={}),
        dict(grants=[{}]),
        dict(grants=draft["grants"] * 2),
        dict(rules=draft["rules"] * 2),
        dict(rules=[dict(draft["rules"][0], path="jobs")]),
        dict(grants=[dict(draft["grants"][0], expires_at=False)]),
        dict(grants=[dict(draft["grants"][0], subject="x" * 1048576)]),
    ):
        with pytest.raises(ValueError):
            studio.propose({**draft, **bad})
    assert studio.snapshot()["changes"] == []


def test_studio_exact_review_and_offboarding(
    config: dict[str, Any], db: Database
) -> None:
    operator = _login(db, reviewer=False)
    author = StudioData(**config, operator=operator, role="author")
    reviewer = StudioData(**config, operator=_login(db, reviewer=True), role="reviewer")
    draft = _draft()
    with pytest.raises(ValueError):
        reviewer.propose(draft)
    change = author.propose(draft)
    assert reviewer.snapshot()["changes"] == [
        dict(id=change, author=operator.user, base=1, status="pending")
    ]
    review = reviewer.inspect(change)
    assert json.loads(json.dumps(review["proposal"])) == draft
    pin = str(review["confirmation"])
    other = author.propose(draft)
    with pytest.raises(ValueError):
        reviewer.decide(other, approve=True, confirmation=pin)
    with pytest.raises(ValueError):
        author.decide(change, approve=True, confirmation=pin)
    assert reviewer.snapshot()["version"] == 1
    reviewer.decide(change, approve=True, confirmation=pin)
    with pytest.raises(ValueError):
        reviewer.decide(change, approve=False, confirmation=pin)
    assert author.snapshot()["version"] == 2
    reviewer.decide(
        other, approve=False, confirmation=str(reviewer.inspect(other)["confirmation"])
    )
    assert author.inspect(other)["status"] == "rejected"
    removal = author.propose(dict(draft, version=2, grants=[]))
    inspection = reviewer.inspect(removal)
    assert (
        json.loads(json.dumps(inspection))["diff"]["grants_removed"] == draft["grants"]
    )
    reviewer.decide(removal, approve=True, confirmation=str(inspection["confirmation"]))
    assert PolicyAuthority(db, tenant="lab").current() == (3, (), _RULES)
    with db._transaction() as cur:
        cur.execute(
            "UPDATE maple_policy.changes SET expires=now() WHERE id=%s", (other,)
        )
    assert other not in str(reviewer.snapshot()["changes"])
    with pytest.raises(DurableError, match="CHANGE_UNAVAILABLE"):
        reviewer.inspect(other)


def test_studio_live_activity_omits_payloads(
    config: dict[str, Any], db: Database, durable_db: Database
) -> None:
    studio = StudioData(**config, operator=_login(db, reviewer=False), role="author")
    initial = studio.snapshot()
    assert initial["runs"] == initial["agents"] == [] and initial["nodes"] == {}
    ws = config["workspace"]
    steps = [[dict(name="verify", policy="pure")]]
    ids = {}
    for workspace, agent in ((ws, "worker"), (ws + "x", "hidden")):
        durable_db.grant(durable_db.user, workspace, "worker", "ticket@1")
        durable_db.grant(durable_db.user, workspace, "submitter")
        durable_db.define(workspace, "ticket", "1", steps)
        Registry(durable_db, workspace).register(agent, ["ticket@1"], ttl=3600)
        ids[workspace] = DurableClient(durable_db, workspace).submit(
            "private-key", "ticket", "1", "private-payload", steps
        )["run_id"]
    authority = PolicyAuthority(db, tenant="lab")
    assert authority.acknowledge(version=1, node="west", allowed=False)
    view = studio.snapshot()
    assert view["nodes"] == {"west": dict(allowed=0, denied=1)}
    assert view["agents"] == [dict(id="worker", capabilities=["ticket@1"], active=True)]
    (run,) = view["runs"]
    assert run["id"] == ids[ws] and run["workflow"] == "ticket"
    assert datetime.fromisoformat(run["created"]).tzinfo
    assert run["tasks"] == [dict(name="verify", stage=0, state="ready", agent=None)]
    for secret in ("hidden", ids[ws + "x"], "private-key", "private-payload"):
        assert secret not in json.dumps(view)
