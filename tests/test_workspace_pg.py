"""Team storage integration tests. Use only an opt-in disposable PostgreSQL lab."""

import hashlib
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from threading import Barrier
from uuid import uuid4

import pytest

from maple.durable import Database, DurableError
from tools._workspace_pg import TeamStore
from tools._workspace_state import Conflict

STATS = dict(latencyMs=23, promptTokens=15, completionTokens=7, costNusd=99, model=True)


@pytest.fixture
def db() -> Database:
    if os.getenv("MAPLE_TEST_POSTGRES") != "1":
        pytest.skip("needs disposable PostgreSQL")
    owner = Database.from_env()
    assert owner.unix_sock and not owner.host
    name = "workspace_" + uuid4().hex
    with closing(owner.connect()) as conn, closing(conn.cursor()) as cur:
        conn.autocommit = True
        cur.execute(f'CREATE DATABASE "{name}"')
    return replace(owner, database=name)


@pytest.fixture
def store(db: Database) -> TeamStore:
    team = TeamStore(db)
    team.install()
    return team


def test_replay_preflights_capacity_without_mutation(store: TeamStore) -> None:
    assert store.replay("red", "t", "a", "Q", None) is None
    assert not store.state("red", "author")["items"]
    assert not store.report("red")
    parent = None
    for i in range(8):
        store.create("red", "alice", "t", str(i), "Q", "A", "book", parent, STATS)
        parent = str(i)
    with pytest.raises(OverflowError, match="thread full"):
        store.replay("red", "t", "extra", "Q", parent)
    for i in range(49):
        store.create("red", "alice", f"t{i}", f"r{i}", "Q", "A", "book", None, STATS)
    with pytest.raises(OverflowError, match="workspace full"):
        store.replay("red", "new", "extra", "Q", None)
    assert store.replay("red", "t", "7", "Q", "6")
    assert len(store.report("red")) == 57


def test_replay_is_scoped_and_ignores_new_answer(store: TeamStore) -> None:
    first = store.create("red", "alice", "t", "r", "Q", "A", "book", None, STATS)
    assert store.create("red", "bob", "t", "r", "Q", "B", "other", None, STATS) == first
    assert store.replay("blue", "t", "r", "Q", None) is None
    store.create("blue", "bob", "t", "r", "Q", "B", "book", None, STATS)
    assert store.state("blue", "author")["items"][0]["draft"] == "B"
    for thread, run, question, parent in [
        ("t", "r", "changed", None),
        ("t", "r", "Q", "other"),
        ("other", "r", "Q", None),
        ("other", "new", "Q", "r"),
        ("t", "new", "Q", None),
    ]:
        with pytest.raises(Conflict):
            store.replay("red", thread, run, question, parent)
    with pytest.raises(PermissionError):
        store.report("green")
    for actor in ("robin", "unknown"):
        with pytest.raises(PermissionError):
            store.create("red", actor, "new", "new", "Q", "A", "book", None, STATS)
    with pytest.raises(ValueError):
        store.create(
            "red",
            "alice",
            "new",
            "new",
            "Q",
            "A",
            "book",
            None,
            dict(STATS, costNusd=-1),
        )
    assert store.state("red", "author")["items"] == [first]
    assert len(store.report("red")) == 1
    assert store.report("blue")[0]["trace"] != store.report("red")[0]["trace"]


def test_concurrent_retry_and_decision_evidence(store: TeamStore, db: Database) -> None:
    gate = Barrier(2)

    def create(actor: str) -> str:
        gate.wait(timeout=5)
        draft = TeamStore(db).create(
            "red", actor, "thread", "run", "question", actor, "book", None, STATS
        )["draft"]
        assert isinstance(draft, str)
        return draft

    def decide(action: str) -> bool:
        gate.wait(timeout=5)
        try:
            TeamStore(db).decide(
                "red", "robin", dict(threadId="thread", revision=2, action=action)
            )
            return True
        except Conflict:
            return False

    with ThreadPoolExecutor(2) as pool:
        assert len(set(pool.map(create, ["bob", "alice"]))) == 1
        store.decide(
            "red",
            "bob",
            dict(threadId="thread", revision=1, action="submit", draft="submitted"),
        )
        assert sum(pool.map(decide, ["approve", "reject"])) == 1
    store.install()
    final, submit, turn = store.report("red")
    assert final["action"] in ("approve", "reject")
    assert [submit["action"], turn["action"]] == ["submit", "turn"]
    assert [event["seq"] for event in (final, submit, turn)] == [3, 2, 1]
    assert turn.keys() == {"seq", "actor", "action", "revision", "at", "trace", *STATS}
    assert turn.items() >= STATS.items()
    assert turn["trace"] == submit["trace"] == final["trace"]
    assert final["latencyMs"] == 0 and final["model"] is False
    assert (
        final["costNusd"] is final["promptTokens"] is final["completionTokens"] is None
    )
    with db._transaction() as cur:
        cur.execute(
            "SELECT draft_sha256 FROM maple_workspace_v1.events "
            "WHERE tenant='red' AND seq >= 2"
        )
        assert [row[0] for row in cur.fetchall()] == [
            hashlib.sha256(b"submitted").hexdigest()
        ] * 2


def test_failed_evidence_insert_rolls_back_state_and_sequence(
    store: TeamStore, db: Database
) -> None:
    with db._transaction() as cur:
        cur.execute(
            "ALTER TABLE maple_workspace_v1.events ADD CHECK (actor <> 'alice')"
        )
    with pytest.raises(DurableError, match="DATABASE_ERROR"):
        store.create("red", "alice", "t", "r", "Q", "A", "book", None, STATS)
    assert not store.state("red", "author")["items"]
    assert not store.report("red")
    store.create("red", "bob", "t", "r", "Q", "A", "book", None, STATS)
    assert store.report("red")[0]["seq"] == 1
    for sql in (
        "UPDATE maple_workspace_v1.events SET actor='bob' WHERE tenant='red'",
        "DELETE FROM maple_workspace_v1.events WHERE tenant='red'",
        "TRUNCATE maple_workspace_v1.events",
    ):
        with pytest.raises(
            DurableError, match="AUDIT_IMMUTABLE"
        ), db._transaction() as cur:
            cur.execute(sql)
    assert len(store.report("red")) == 1


def test_report_keeps_latest_hundred_events(store: TeamStore) -> None:
    store.create("red", "alice", "t", "r", "Q", "A", "book", None, STATS)
    for revision in range(1, 101, 2):
        store.decide(
            "red",
            "bob",
            dict(threadId="t", revision=revision, action="submit", draft="edited"),
        )
        store.decide(
            "red", "robin", dict(threadId="t", revision=revision + 1, action="reject")
        )
    assert [event["seq"] for event in store.report("red")] == list(range(101, 1, -1))


def test_model_history_usage_and_replay(
    store: TeamStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tools._workspace_team import Reader, Team

    prior = []

    def reply(
        question: str, history: list[dict[str, str]], article: str, model: str
    ) -> dict[str, object]:
        assert model == "qwen3-8b"
        assert "30 days" in article
        prior.append([row["question"] for row in history])
        return dict(
            choices=[
                dict(
                    finish_reason="stop",
                    message=dict(
                        role="assistant",
                        content="<think>marker</think>\nWithin 30 days.",
                    ),
                )
            ],
            usage=dict(prompt_tokens=60, completion_tokens=8),
        )

    monkeypatch.setattr("tools._workspace_answer._request", reply)
    team = Team(store, "qwen3-8b", (100, 300))
    first, worked = team.turn(
        "red", "alice", "thread", "one", "Can I return my order?", None
    )
    assert worked and first["draft"] == "Within 30 days."
    args = ("red", "bob", "thread", "two", "How long?", "one")
    second, worked = team.turn(*args)
    assert worked and second["revision"] == 2
    assert team.turn(*args) == (second, False)
    assert prior == [[], ["Can I return my order?"]]
    audit = Reader(store, "red").snapshot()
    assert audit["summary"]["promptTokens"] == 120
    assert audit["summary"]["completionTokens"] == 16
    assert audit["summary"]["costNusd"] == 16800
    assert len(audit["events"]) == 2
    assert all(e["modelId"] == "qwen3-8b" for e in audit["events"])
    assert all(text not in str(audit) for text in ("marker", "Within", "How long?"))
    assert not Reader(store, "blue").snapshot()["events"]


def test_invalid_principal_never_opens_database(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unexpected(*args: object) -> None:
        pytest.fail("unauthorized request reached database")

    monkeypatch.setattr(Database, "_transaction", unexpected)
    team = TeamStore(Database(user="owner", database="lab", unix_sock="/unused"))
    with pytest.raises(PermissionError):
        team.state("red", "guest")
    with pytest.raises(PermissionError):
        team.state("green", "author")
    with pytest.raises(PermissionError):
        team.replay("green", "t", "r", "Q", None)
    with pytest.raises(PermissionError):
        team.create("green", "alice", "t", "r", "Q", "A", "book", None, STATS)
    with pytest.raises(PermissionError):
        team.decide("green", "robin", dict(action="approve", threadId="t", revision=2))
    with pytest.raises(PermissionError):
        team.decide("red", "alice", dict(action="approve", threadId="t", revision=2))
