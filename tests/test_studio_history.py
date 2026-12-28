"""Private Studio history contract against a disposable restricted login."""

from __future__ import annotations

import os
from contextlib import ExitStack
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Iterator
from unittest.mock import Mock
from uuid import uuid4

import pytest

from maple.durable import Database, DurableError
from tests.studio_lab import TENANT, WORKSPACE, _cluster, prepare
from tools._studio_data import StudioData
from tools._studio_history import history, investigate, timeline


def test_invalid_requests_never_open_a_database() -> None:
    source = Mock(spec=StudioData)
    for body in (
        None,
        {},
        {"queue": "all"},
        {"queue": [], "cursor": ""},
        {"queue": "all", "cursor": "", "workspace": "elsewhere"},
        {"queue": "active", "cursor": ""},
        *(
            {"queue": "all", "cursor": value}
            for value in (None, 0, "!", "YQ==", "A" * 129)
        ),
    ):
        with pytest.raises(ValueError):
            history(source, body)
    request: object
    for request in (
        [],
        {},
        {"id": None},
        {"id": "bad"},
        {"id": str(uuid4()), "tenant": TENANT},
    ):
        with pytest.raises(ValueError):
            timeline(source, request)
    assert not source.mock_calls


@pytest.fixture(scope="module")
def lab() -> Iterator[tuple[StudioData, Database]]:
    if os.environ.get("MAPLE_TEST_POSTGRES") != "1":
        pytest.skip("requires local PostgreSQL binaries")
    with TemporaryDirectory(prefix="history-") as tmp, ExitStack() as stack:
        owner = _cluster(Path(tmp) / "db", stack)
        runtime = prepare(owner, stack)
        source = StudioData(
            tenant=TENANT,
            workspace=WORKSPACE,
            operator=replace(owner, user="author"),
            reporting=replace(owner, user="reporter"),
            runtime=runtime,
            role="author",
        )
        stack.callback(source.close)
        yield source, replace(runtime, user=owner.user)


@pytest.mark.durable
def test_role_and_tenant_mismatch_fail_closed(
    lab: tuple[StudioData, Database], monkeypatch: pytest.MonkeyPatch
) -> None:
    source, _ = lab
    for field, value in (("role", "reviewer"), ("_tenant", "elsewhere")):
        with monkeypatch.context() as patch:
            patch.setattr(source, field, value)
            with pytest.raises(DurableError):
                history(source, {"queue": "all", "cursor": ""})
            with pytest.raises(DurableError):
                timeline(source, {"id": str(uuid4())})


@pytest.mark.durable
def test_scoped_history_and_timeline(
    lab: tuple[StudioData, Database], monkeypatch: pytest.MonkeyPatch
) -> None:
    source, owner = lab
    first = {"queue": "all", "cursor": ""}
    original = history(source, first)
    assert original == {"runs": source._activity()["runs"], "next": ""}
    key = original["runs"][0]["id"]
    with owner._transaction() as cur:
        # Force a timestamp tie across a page boundary, then older runs.
        cur.execute(
            """
            INSERT INTO maple_v1.runs(workspace,principal,submission_key,
                workflow,version,payload,created_at,state)
            SELECT %s,'private',i::text,'supplier-screening','1','{}',
                CASE WHEN i<=52 THEN '2020-01-01' ELSE '2019-01-01' END::timestamptz,
                CASE WHEN i<=52 THEN 'awaiting_approval' ELSE 'needs_reconciliation' END
            FROM generate_series(1,54) i
            """,
            (WORKSPACE,),
        )
        cur.execute(
            """
            INSERT INTO maple_v1.events(run_id,revision,kind,principal,reason)
            SELECT %s,9007199254740992+i,'completed','private','private reason'
            FROM generate_series(1,101) i
            """,
            (key,),
        )
        cur.execute(
            "SELECT run_id FROM maple_v1.runs WHERE workspace=%s "
            "ORDER BY created_at DESC,run_id",
            (WORKSPACE,),
        )
        expected = [row[0] for row in cur.fetchall()]
    page = history(source, first)
    assert page["runs"] == source._activity()["runs"]
    assert page["next"] and len(page["next"]) <= 128
    last = history(source, {"queue": "all", "cursor": page["next"]})
    assert not last["next"]
    assert [run["id"] for run in page["runs"] + last["runs"]] == expected
    assert "private" not in str(page)
    with pytest.raises(ValueError):
        history(source, {"queue": "approval", "cursor": page["next"]})
    approvals = history(source, {"queue": "approval", "cursor": ""})
    assert approvals["next"] and len(approvals["runs"]) == 50
    assert all(run["state"] == "awaiting_approval" for run in approvals["runs"])
    uncertain = history(source, {"queue": "uncertain", "cursor": ""})
    assert [run["state"] for run in uncertain["runs"]] == ["needs_reconciliation"] * 2
    result = timeline(source, {"id": key})
    assert result["more"] is True
    assert [event["revision"] for event in result["events"]] == [
        str(2**53 + i) for i in range(2, 102)
    ]
    for event in result["events"]:
        assert set(event) == {"revision", "kind", "at"}
        assert event["kind"] == "completed"
        assert datetime.fromisoformat(event["at"]).tzinfo is not None
    same = investigate(source, {"id": key})
    assert same and same["events"] == result["events"] and same["observed"] is None
    monkeypatch.setattr(source, "_workspace", "elsewhere")
    ledger = Mock()
    monkeypatch.setattr(source, "_ledger", ledger)
    assert investigate(source, {"id": key}) is None
    assert not ledger.mock_calls
    assert history(source, first) == {"runs": [], "next": ""}
    assert timeline(source, {"id": key}) == {"events": [], "more": False}
