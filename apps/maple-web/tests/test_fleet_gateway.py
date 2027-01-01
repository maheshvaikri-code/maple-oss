"""End-to-end assurance across a real socket, disposable database and workers."""

from __future__ import annotations

import json
from http.client import HTTPConnection
from typing import Any
from uuid import uuid4

from fleet_lab import lab


def test_issuer_and_fleet_scope() -> None:
    with lab(workers=0) as (origin, codes):

        def post(
            route: str,
            data: dict[str, Any],
            token: str = "",
            expected: int = 200,
            source: str = origin,
        ) -> dict[str, Any]:
            headers = {"Origin": source, "Content-Type": "application/json"}
            if token:
                headers["Authorization"] = "Bearer " + token
            client = HTTPConnection(origin.removeprefix("http://"), timeout=10)
            try:
                client.request("POST", "/api/" + route, json.dumps(data), headers)
                response = client.getresponse()
                body = response.read()
                assert response.status == expected, (route, response.status, body)
                assert response.getheader("Cache-Control") == "no-store"
                assert "frame-ancestors 'none'" in str(
                    response.getheader("Content-Security-Policy")
                )
                for sensitive in [token, *codes.values()]:
                    assert not sensitive or sensitive.encode() not in body
                result: dict[str, Any] = json.loads(body)
                return result
            finally:
                client.close()

        assertion = {"assertion": codes["alice"]}
        post("exchange", assertion, expected=403, source="https://other.invalid")
        post("exchange", dict(assertion, role="operator"), expected=400)
        tokens = {
            user: post("exchange", {"assertion": code})["token"]
            for user, code in codes.items()
        }
        post("exchange", assertion, expected=403)
        actor = tokens["alice"]
        viewer = tokens["robin"]
        other = tokens["bob"]
        ops = tokens["sam"]
        post("snapshot", {}, expected=401)
        post("snapshot", {}, actor, 403, "https://other.invalid")
        post("snapshot", {"tenant": "blue"}, actor, 400)
        post("revoke", {"actor": "robin"}, actor, 403)
        data = dict(
            workflow="support",
            context={"topic": "billing", "units": 2},
            key=str(uuid4()),
        )
        post("submit", data, viewer, 403)
        post("submit", dict(data, workflow="unknown"), actor, 400)
        post(
            "submit",
            dict(data, context={"topic": "billing", "units": True}),
            actor,
            400,
        )
        post(
            "submit", dict(data, context={"topic": "billing", "units": 20}), actor, 403
        )
        root = post("submit", data, actor)
        assert root["status"] == "queued"
        assert post("submit", data, actor)["id"] == root["id"]
        post(
            "submit", dict(data, context={"topic": "delivery", "units": 2}), actor, 409
        )
        post("get", {"id": root["id"]}, other, 404)
        assert post("snapshot", {}, other)["runs"] == []
        assert post("snapshot", {}, viewer)["audit"] == []
        assert post("snapshot", {}, ops)["audit"]
        post("revoke", {"actor": "bob"}, ops, 400)
        post("revoke", {"actor": codes["alice"]}, ops, 400)
        post("revoke", {"actor": "alice"}, ops)
        changes = [
            ev
            for ev in post("snapshot", {}, ops)["audit"]
            if ev["action"] == "revoke_actor"
        ]
        assert [(ev["actor"], ev["target"]) for ev in changes] == [("sam", "alice")]
        post("snapshot", {}, actor, 403)
        post("logout", {}, viewer)
        post("snapshot", {}, viewer, 403)


def test_dispatch_control_is_scoped_and_revision_checked() -> None:
    from time import monotonic, sleep

    with lab(workers=1) as (origin, codes):

        def call(
            route: str, body: dict[str, Any], token: str = "", status: int = 200
        ) -> dict[str, Any]:
            http = HTTPConnection(origin.removeprefix("http://"), timeout=10)
            headers = {"Origin": origin, "Content-Type": "application/json"}
            if token:
                headers["Authorization"] = "Bearer " + token
            try:
                http.request("POST", "/api/" + route, json.dumps(body), headers)
                response = http.getresponse()
                assert response.status == status
                result: dict[str, Any] = json.loads(response.read())
                return result
            finally:
                http.close()

        operator = call("exchange", dict(assertion=codes["sam"]))["token"]
        runner = call("exchange", dict(assertion=codes["alice"]))["token"]
        other = call("exchange", dict(assertion=codes["bob"]))["token"]
        deadline = monotonic() + 5
        while not (
            call("snapshot", {}, operator)["workers"]
            and call("snapshot", {}, other)["workers"]
        ):
            assert monotonic() < deadline
            sleep(0.1)
        pause = dict(worker="worker-1", paused=True, revision=0)
        call("dispatch", pause, runner, 403)
        call("dispatch", pause, operator)
        call("dispatch", pause, operator, 409)
        assert call("snapshot", {}, operator)["workers"][0]["paused"]
        assert not call("snapshot", {}, other)["workers"][0]["paused"]
        call("dispatch", dict(pause, paused=False, revision=1), operator)
        assert not call("snapshot", {}, operator)["workers"][0]["paused"]
        events = call("snapshot", {}, operator)["audit"]
        assert [
            (e["action"], e["actor"], e["target"], e["revision"])
            for e in events
            if e["action"] in ("pause", "resume")
        ] == [("resume", "sam", "worker-1", 2), ("pause", "sam", "worker-1", 1)]
