"""SC1 across independent database logins."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier
from uuid import uuid4

import pytest

from maple.durable.context import SharedContext
from maple.durable.coordination import Coordination, Entry, install_coordination
from maple.durable.db import Database, DurableError

pytestmark = pytest.mark.durable


@pytest.fixture
def sessions(durable_db: Database) -> tuple[SharedContext, SharedContext]:
    install_coordination(durable_db)
    workspace = "context-" + uuid4().hex

    def login(user: str) -> SharedContext:
        durable_db.grant(user, workspace, "worker", "coordination")
        return SharedContext(
            Coordination(replace(durable_db, user=user), workspace), "demo"
        )

    return login("maple_test_worker"), login("maple_test_client")


def test_resume_and_retry(sessions: tuple[SharedContext, SharedContext]) -> None:
    a, b = sessions
    assert a.read() is None and a.recall("topic") is None
    a.append("one", "user", "Hello", expected=0)
    fact = a.remember("topic", {"id": 1}, expected=0)
    assert b.recall("topic") == fact == Entry(1, {"id": 1}, None)
    latest = b.append("two", "assistant", "Hi", expected=1)
    assert latest == Entry(
        2,
        [
            {"turn_id": "one", "role": "user", "text": "Hello"},
            {"turn_id": "two", "role": "assistant", "text": "Hi"},
        ],
        None,
    )
    assert a.append("one", "user", "Hello", expected=0) == latest
    with pytest.raises(DurableError, match="TURN_CONFLICT"):
        a.append("one", "assistant", "Hello", expected=2)
    with pytest.raises(DurableError, match="STALE_VERSION"):
        a.append("three", "user", "late", expected=1)
    with pytest.raises(DurableError, match="STALE_VERSION"):
        a.remember("topic", "late", expected=0)
    assert b.read() == latest and b.recall("topic") == fact
    assert (
        b.remember("topic", None, expected=1)
        == a.recall("topic")
        == Entry(2, None, None)
    )
    other = replace(a, name="other")
    assert other.read() is None and other.recall("topic") is None


@pytest.mark.parametrize("identical", [True, False])
def test_concurrent_append(
    sessions: tuple[SharedContext, SharedContext], identical: bool
) -> None:
    start = Barrier(2, timeout=10)

    def attempt(session: SharedContext) -> Entry | None:
        turn_id = "same" if identical else session.coordination.db.user
        start.wait()
        try:
            return session.append(turn_id, "user", "Hello", expected=0)
        except DurableError as exc:
            assert exc.code == "STALE_VERSION"
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, sessions))
    saved = sessions[0].read()
    assert saved is not None and saved.version == 1
    assert results.count(saved) == (2 if identical else 1)


def test_boundaries(sessions: tuple[SharedContext, SharedContext]) -> None:
    a, b = sessions
    for token in ("", "x:y", "x.y", "a\n", "a" * 49):
        with pytest.raises(DurableError, match="INVALID_IDENTIFIER"):
            replace(a, name=token)
        with pytest.raises(DurableError, match="INVALID_IDENTIFIER"):
            a.remember(token, None, expected=0)
        with pytest.raises(DurableError, match="INVALID_IDENTIFIER"):
            a.append(token, "user", "Hello", expected=0)
    for role, text in (
        ("system", "Hello"),
        ("user", " "),
        ("user", "\0"),
        ("user", "é" * 4097),
    ):
        with pytest.raises(DurableError, match="INVALID_TURN"):
            a.append("one", role, text, expected=0)
    with pytest.raises(DurableError, match="INVALID_JSON"):
        a.remember("key", "x" * 65536, expected=0)
    assert b.read() is None and b.recall("key") is None
    body = "é" * 4096
    for i in range(7):
        a.append(str(i), "user", body, expected=i)
    saved = b.read()
    with pytest.raises(DurableError, match="CONTEXT_FULL"):
        b.append("last", "user", body, expected=7)
    with pytest.raises(DurableError, match="INVALID_VERSION"):
        b.append("0", "user", body, expected=False)
    assert a.read() == saved


def test_forbidden_and_corrupt(sessions: tuple[SharedContext, SharedContext]) -> None:
    a, b = sessions
    other = replace(a, coordination=replace(a.coordination, workspace=uuid4().hex))
    with pytest.raises(DurableError, match="FORBIDDEN"):
        other.append("one", "user", "Hello", expected=0)
    with pytest.raises(DurableError, match="FORBIDDEN"):
        other.recall("topic")
    corrupt = a.coordination.write("ctx1:demo:turns", [{}], expected=0)
    with pytest.raises(DurableError, match="INVALID_CONTEXT"):
        b.append("one", "user", "Hello", expected=1)
    assert b.coordination.read("ctx1:demo:turns") == corrupt


def test_full_transcript_still_replays(
    sessions: tuple[SharedContext, SharedContext],
) -> None:
    a, b = sessions
    for i in range(128):
        saved = a.append(str(i), "user", "Hi", expected=i)
    assert saved.version == 128
    with pytest.raises(DurableError, match="CONTEXT_FULL"):
        b.append("more", "user", "Hi", expected=128)
    assert b.append("0", "user", "Hi", expected=0) == saved == a.read()
