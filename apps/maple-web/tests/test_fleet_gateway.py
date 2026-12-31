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
        post("revoke", {"actor": "alice"}, ops)
        post("snapshot", {}, actor, 403)
        post("logout", {}, viewer)
        post("snapshot", {}, viewer, 403)
