"""Exercise the isolated Time Travel API across real worker and Studio boundaries."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from http.client import HTTPConnection
from threading import Thread
from typing import Any, Iterator
from unittest.mock import patch
from uuid import uuid4

import pytest

from maple.durable import DurableClient
from maple.timetravel import TimeTravel
from tests.time_travel_lab import cluster, seed, server
from tools.management_studio import StudioServer

pytestmark = pytest.mark.skipif(
    os.name != "posix"
    or sys.version_info < (3, 11)
    or not shutil.which("initdb")
    or os.geteuid() == 0,
    reason="unprivileged PostgreSQL lab required",
)


@contextmanager
def listener(app: StudioServer) -> Iterator[StudioServer]:
    with app:
        thread = Thread(target=app.serve_forever, kwargs={"poll_interval": 0.05})
        thread.start()
        try:
            yield app
        finally:
            app.shutdown()
            thread.join(5)
            assert not thread.is_alive()


def post(
    app: StudioServer,
    path: str,
    body: dict[str, Any],
    status: int = 200,
    *,
    token: str | None = None,
    origin: str | None = None,
) -> dict[str, Any]:
    __tracebackhide__ = True
    with closing(HTTPConnection("127.0.0.1", app.server_port, timeout=10)) as c:
        c.request(
            "POST",
            "/api/" + path,
            json.dumps(body),
            {
                "Authorization": "Bearer " + (app.token if token is None else token),
                "Origin": origin or app.origin,
                "Content-Type": "application/json",
            },
        )
        r = c.getresponse()
        assert r.status == status
        assert r.getheader("Cache-Control") == "no-store"
        result = json.loads(r.read())
        assert app.token not in json.dumps(result)
        return dict(result)


def test_worker_loss_capture_replay_and_restart() -> None:
    pytest.importorskip("pg8000")
    with cluster() as db:
        original = seed(db, "red", crash=True)
        travel = TimeTravel(db, "red")
        uid = original["id"]
        client = DurableClient(db, "red")
        events = client.history(uid)
        assert [
            e["generation"]
            for e in events
            if e["kind"] == "claimed" and e["stage"] == 1
        ] == [1, 2]
        assert any(e["kind"] == "approve" and e["principal"] != "owner" for e in events)
        assert travel.capture(uid) == original
        assert original["review"] == "recorded"
        other = TimeTravel(db, "blue")
        with pytest.raises(LookupError):
            other.capture(uid)
        assert other.history() == []
        with patch(
            "maple.timetravel._scenario.step", side_effect=AssertionError
        ) as step:
            for index, frame in enumerate(original["frames"]):
                assert travel.replay(uid, index) == frame
            step.assert_not_called()
        child = travel.fork(
            uid, original["digest"], 1, {"agent": "speed"}, str(uuid4())
        )
        assert child["review"] == "required"
        assert child["frames"][:2] == original["frames"][:2]
        grandchild = travel.fork(
            child["id"], child["digest"], 2, {"model": "detailed"}, str(uuid4())
        )
        assert grandchild["parent"] == child["id"]
        assert travel.compare(child["id"], grandchild["id"])["delta"]["tokens"] > 0
        assert travel.compare(uid, uid)["candidate"]["newTokens"] == 0
        assert client.history(uid) == events
        with listener(server(db, "red")) as app:
            before = post(app, "snapshot", {})
            old = app.token
        # Read the same branch in a new interpreter without starting workers.
        assert db.unix_sock
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                "import sys, json\n"
                "from maple.durable import Database\n"
                "from maple.timetravel import TimeTravel\n"
                "db = Database('owner', 'maple_time_travel', unix_sock=sys.argv[1])\n"
                "print(json.dumps(TimeTravel(db, 'red').replay(sys.argv[2], 3)))",
                db.unix_sock,
                grandchild["id"],
            ],
            env={k: os.environ[k] for k in ("PATH", "PYTHONPATH") if k in os.environ},
            capture_output=True,
            check=True,
            timeout=15,
        )
        assert json.loads(result.stdout) == grandchild["frames"][3]
        with listener(server(db, "red")) as fresh:
            post(fresh, "snapshot", {}, 403, token=old)
            assert post(fresh, "snapshot", {}) == before
            assert before["runs"] == [original, child, grandchild]


def test_two_listeners_share_one_branch_and_refuse_untrusted_calls() -> None:
    __tracebackhide__ = True
    pytest.importorskip("pg8000")
    with cluster() as db:
        original = seed(db, "red")
        with listener(server(db, "red")) as a, listener(
            server(db, "red")
        ) as b, listener(server(db, "blue")) as blue:
            uid = original["id"]
            request = dict(
                id=uid,
                digest=original["digest"],
                index=0,
                changes={"days": 3},
                requestId=str(uuid4()),
            )
            post(a, "branch", request, 403, token=b.token)
            post(a, "branch", request, 403, origin="https://example.invalid")
            post(a, "decide", {}, 403)
            post(a, "branch", dict(request, tenant="blue"), 400)
            post(blue, "branch", request, 409)
            post(blue, "replay", dict(id=uid, index=0), 409)
            post(a, "branch", dict(request, digest="a" * 64), 409)
            for changes in [
                {"approve": True},
                {"model": "live"},
                {"url": "http://example.invalid"},
                {"tool": "purchase"},
                {"days": True},
            ]:
                post(a, "branch", dict(request, changes=changes), 400)
            assert post(a, "snapshot", {})["runs"] == [original]
            with ThreadPoolExecutor(2) as executor:
                responses = list(
                    executor.map(lambda app: post(app, "branch", request), [a, b])
                )
            assert responses[0] == responses[1]
            run = responses[0]["run"]
            assert run["frames"][0] == original["frames"][0]
            assert run["review"] == "required"
            assert (
                post(b, "compare", dict(left=uid, right=run["id"]))
                == responses[0]["comparison"]
            )
            assert (
                post(b, "replay", dict(id=run["id"], index=3))["frame"]
                == run["frames"][3]
            )
            post(a, "branch", dict(request, changes={"days": 4}), 409)
            assert post(b, "snapshot", {})["runs"] == [original, run]
            assert post(blue, "snapshot", {})["runs"] == []


def test_source_and_journal_corruption_are_distinct() -> None:
    pytest.importorskip("pg8000")
    with cluster() as db:
        original = seed(db, "red")
        travel = TimeTravel(db, "red")
        uid = original["id"]
        with pytest.raises(ValueError):
            travel.capture("invalid")
        with pytest.raises(LookupError):
            travel.capture(str(uuid4()))
        with db._transaction() as cur:
            cur.execute("SET LOCAL session_replication_role = replica")
            cur.execute("UPDATE maple_v1.tasks SET output='{}' WHERE stage=2")
        with pytest.raises(RuntimeError, match="outputs"):
            travel.capture(uid)
        assert travel.replay(uid, 2) == original["frames"][2]
        # Simulate a damaged source below its append-only guard, in this lab only.
        with db._transaction() as cur:
            cur.execute("SET LOCAL session_replication_role = replica")
            cur.execute(
                "UPDATE maple_v1.events SET principal='owner' WHERE kind='approve'"
            )
        with pytest.raises(RuntimeError, match="history"):
            travel.capture(uid)
        assert travel.history() == [original]
        with listener(server(db, "red")) as app:
            with closing(HTTPConnection("127.0.0.1", app.server_port, timeout=10)) as c:
                c.request("GET", "/team.js")
                assert c.getresponse().status == 404
            post(app, "budget", {}, 403)
            post(app, "replay", dict(id=uid, index=True), 400)
            post(app, "replay", dict(id="invalid", index=1), 400)
            assert post(app, "snapshot", {})["runs"] == [original]
            with db._transaction() as cur:
                cur.execute("SET LOCAL session_replication_role = replica")
                cur.execute("UPDATE travel_v1.runs SET digest=repeat('0',64)")
            post(app, "snapshot", {}, 503)
            post(app, "replay", dict(id=uid, index=0), 503)
