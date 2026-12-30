"""End-to-end qualification for the synthetic enterprise lab only."""

from __future__ import annotations

import json
import os
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from http.client import HTTPConnection
from typing import Any
from unittest.mock import patch
from urllib.parse import parse_qsl, urlsplit

import pytest

from tests.test_workspace_team import call

pytestmark = pytest.mark.skipif(
    os.name != "posix"
    or sys.version_info < (3, 11)
    or not shutil.which("initdb")
    or os.geteuid() == 0,
    reason="private unprivileged PostgreSQL lab required",
)

WORK = dict(
    threadId="private-thread", runId="private-run", question="refund?", document=""
)


def test_enterprise_gateways() -> None:
    __tracebackhide__ = True
    pytest.importorskip("pg8000")
    from tests.workspace_enterprise_lab import cluster, launch

    with cluster() as socket:
        with launch(socket, initialize=True) as a, launch(socket) as b:
            red = a["tenants"]["red"]
            other = b["tenants"]["red"]
            blue = b["tenants"]["blue"]
            url = a["url"]

            def invoke(path: str, body: dict[str, Any], *statuses: int) -> Any:
                return call(url, red["alice"], path, body, statuses or (200,))

            call(url, red["robin"], "/work", WORK, (403,))
            invoke("/turn", WORK, 403)
            invoke("/work", dict(WORK, tenant="blue"), 400)
            invoke("/work", dict(WORK, document="é" * 2049), 400)
            invoke("/work", dict(WORK, document="\x00"), 400)
            state = invoke("/work", WORK)
            assert [s["agent"] for s in state["items"][0]["steps"]] == [
                "router",
                "researcher",
                "evaluator",
            ]
            assert invoke("/work", WORK)["items"] == state["items"]
            invoke("/work", dict(WORK, document="different"), 409)
            assert call(b["url"], blue["alice"], "/state", {})["items"] == []
            assert call(b["url"], other["robin"], "/state", {})["items"] == []
            followup = dict(
                WORK, question="How long?", runId="follow", parentRunId=WORK["runId"]
            )
            item = call(b["url"], other["bob"], "/work", followup)["items"][0]
            assert "30 days" in item["draft"] and len(item["history"]) == 1
            decision = dict(
                threadId=WORK["threadId"],
                revision=2,
                action="submit",
                draft=item["draft"],
            )
            invoke("/decision", decision)
            review = call(b["url"], other["robin"], "/state", {})["items"][0]
            assert "history" not in review and review["status"] == "pending"
            change = dict(threadId=WORK["threadId"], revision=3, archived=True)
            invoke("/archive", change, 409)
            approve = dict(threadId=WORK["threadId"], revision=3, action="approve")
            invoke("/decision", approve, 403)
            with ThreadPoolExecutor(2) as pool:
                results = list(
                    pool.map(
                        lambda app: call(
                            app["url"],
                            app["tenants"]["red"]["robin"],
                            "/decision",
                            approve,
                            (200, 409),
                        ),
                        [a, b],
                    )
                )
            assert results.count(409) == 1
            receipt = invoke("/state", {})["items"][0]["receipt"]
            assert receipt
            change["revision"] = 4
            call(url, red["robin"], "/archive", change, (403,))
            assert invoke("/archive", change)["items"][0]["archived"]
            doc = dict(
                WORK,
                runId="doc",
                threadId="doc",
                question="Orion",
                document="Orion ships Tuesday.",
            )
            assert "Tuesday" in invoke("/work", doc)["items"][0]["draft"]
            studio = red["studio"]
            admin = red["budget"]
            snapshot = call(studio["url"], studio["key"], "/api/snapshot", {})
            assert snapshot["summary"]["count"] == 5
            assert not any(
                word in json.dumps(snapshot)
                for word in ["private", "Orion", "Tuesday", receipt]
            )
            assert snapshot["policy"]["used"]["router"] > 0
            policy = dict(revision=1, tokens=0, costNusd=0)
            call(studio["url"], studio["key"], "/api/budget", policy, (403,))
            call(admin["url"], studio["key"], "/api/budget", policy, (403,))
            call(
                admin["url"],
                admin["key"],
                "/api/budget",
                dict(policy, tokens=True),
                (400,),
            )
            call(admin["url"], admin["key"], "/api/budget", policy)
            call(admin["url"], admin["key"], "/api/budget", policy, (409,))
            call(
                b["url"],
                other["bob"],
                "/work",
                dict(WORK, threadId="t", runId="r"),
                (429,),
            )
            invoke("/work", WORK)
            call(b["url"], blue["alice"], "/work", WORK)
        with launch(socket) as c:
            alice = c["tenants"]["red"]["alice"]
            saved = call(c["url"], alice, "/state", {})["items"][-1]
            assert saved["receipt"] == receipt and saved["archived"]
            restored = call(c["url"], alice, "/archive", dict(change, archived=False))
            assert not restored["items"][-1]["archived"]


def test_sso_gateway() -> None:
    __tracebackhide__ = True
    pytest.importorskip("pg8000")
    from tests.test_studio_oidc import _token
    from tests.test_workspace_identity import _ACCOUNTS, _BEGIN, _SETTINGS
    from tests.workspace_enterprise_lab import cluster
    from tools._studio_oidc import OIDC
    from tools._workspace_enterprise import Enterprise
    from tools._workspace_identity import Identity
    from tools.workspace import Server, _start

    with cluster() as socket, ExitStack() as stack:
        stack.enter_context(
            patch.dict(
                os.environ,
                dict(
                    MAPLE_PG_USER="owner",
                    MAPLE_PG_SOCKET=socket,
                    MAPLE_PG_DATABASE="maple_workspace_enterprise",
                ),
                clear=True,
            )
        )
        team = Enterprise.open_lab(True, None)
        server = stack.enter_context(Server(team=team, identity=Identity(_ACCOUNTS)))
        assert not server.tokens
        with pytest.raises(ValueError), Server(team=team):
            pytest.fail("key mode opened OIDC data")
        with pytest.raises(ValueError), Server(
            team=team, identity=Identity({"red.alice": _SETTINGS})
        ):
            pytest.fail("different assignment opened OIDC data")
        with Server(team=team, identity=Identity(_ACCOUNTS)) as peer:
            assert not peer.tokens
        _start(stack, server)
        url = "http://" + server.host

        def post(route: str, body: dict[str, str]) -> Any:
            conn = HTTPConnection(server.host, timeout=5)
            try:
                conn.request(
                    "POST",
                    route,
                    json.dumps(body),
                    {"Origin": url, "Content-Type": "application/json"},
                )
                res = conn.getresponse()
                assert res.status == 200
                return json.loads(res.read())
            finally:
                conn.close()

        def login() -> str:
            req = dict(parse_qsl(urlsplit(post("/auth/begin", _BEGIN)["url"]).query))
            token = _token(req, iss=_SETTINGS["issuer"], aud="workspace", sub="first")
            with patch.object(OIDC, "_exchange", return_value=token):
                key = post(
                    "/auth/finish", dict(_BEGIN, code="test", state=req["state"])
                )["key"]
            return str(key)

        key = login()
        assert call(url, key, "/state", {})["actor"] == "alice"
        from maple._http_contract import decode_object

        def revoke(raw: bytes, *, max_depth: int) -> dict[str, Any]:
            assert server.identity
            server.identity.logout(key)
            return decode_object(raw, max_depth=max_depth)

        with patch("tools.workspace.decode_object", revoke):
            call(url, key, "/work", WORK, (403,))
        assert not team.read("red", "alice")["items"]
        key = login()
        from tools import _workspace_agents

        execute = _workspace_agents.execute

        def revoke_during_execution(*args: Any) -> Any:
            result = execute(*args)
            assert server.identity
            server.identity.logout(key)
            return result

        with patch.object(_workspace_agents, "execute", revoke_during_execution):
            call(url, key, "/work", WORK, (403,))
        assert not team.read("red", "alice")["items"]
        key = login()
        call(url, key, "/logout", {})
        call(url, key, "/state", {}, (403,))


def test_activity_fencing_and_archive_age() -> None:
    pytest.importorskip("pg8000")
    from threading import Event

    from tests.workspace_enterprise_lab import cluster
    from tools import _workspace_agents
    from tools._workspace_enterprise import Enterprise
    from tools._workspace_state import Conflict

    with cluster() as socket, patch.dict(
        os.environ,
        dict(
            MAPLE_PG_USER="owner",
            MAPLE_PG_SOCKET=socket,
            MAPLE_PG_DATABASE="maple_workspace_enterprise",
        ),
        clear=True,
    ):
        first = Enterprise.open_lab(True, None)
        second = Enterprise.open_lab(False, None)
        started, release = Event(), Event()
        run = _workspace_agents.execute

        def delay(*args: Any) -> Any:
            args[-1]("researcher")
            started.set()
            assert release.wait(8)
            return run(*args)

        with patch.object(_workspace_agents, "execute", delay), ThreadPoolExecutor(
            1
        ) as pool:
            pending = pool.submit(first.work, "red", "alice", WORK)
            try:
                assert started.wait(4)
                assert second.read("red", "bob")["activity"][0]["agent"] == "researcher"
                assert second.read("blue", "bob")["activity"] == []
                assert second.read("red", "robin")["activity"] == []
                with pytest.raises(Conflict):
                    second.work("red", "bob", WORK)
                with first.store._db._transaction() as cur:
                    cur.execute(
                        "UPDATE maple_workspace_v1.jobs "
                        "SET expires=now() - interval '1 hour'"
                    )
                assert second.read("red", "alice")["activity"] == []
            finally:
                release.set()
            with pytest.raises(Conflict):
                pending.result()
        assert not second.read("red", "bob")["items"]
        with patch.object(_workspace_agents, "execute", side_effect=OSError):
            with pytest.raises(OSError):
                first.work("red", "alice", WORK)
        assert not second.read("red", "bob")["activity"]
        second.work("red", "bob", WORK)
        thread = WORK["threadId"]
        first.read(
            "red",
            "alice",
            dict(threadId=thread, revision=1, action="submit", draft="approved text"),
        )
        second.read("red", "robin", dict(threadId=thread, revision=2, action="approve"))
        with first.store._db._transaction() as cur:
            cur.execute("SET LOCAL TIME ZONE 'UTC'")
            cur.execute("SELECT count(*) FROM maple_workspace_v1.events")
            assert cur.fetchone()[0] == 3
        with patch("tools._workspace_enterprise.time", return_value=4102444800):
            assert first.read("red", "alice")["items"][0]["archived"]
            first.archive(
                "red", "alice", dict(threadId=thread, revision=3, archived=False)
            )
            assert not second.read("red", "bob")["items"][0]["archived"]
