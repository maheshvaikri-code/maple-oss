"""Real HTTP and isolated session checks for the Agent Harness profile."""

from __future__ import annotations

import json
from http.client import HTTPConnection
from typing import Any
from uuid import uuid4

import agent_lab
import pytest


def test_isolation_and_review() -> None:
    with agent_lab.lab() as (origin, sessions):
        codes = sessions.issue()

        def call(
            action: str,
            token: str = "",
            status: int = 200,
            source: str = origin,
            **data: Any,
        ) -> dict[str, Any]:
            headers = {"Origin": source, "Content-Type": "application/json"}
            if token:
                headers["Authorization"] = "Bearer " + token
            conn = HTTPConnection(origin.split("//")[1], timeout=5)
            try:
                conn.request("POST", "/api/" + action, json.dumps(data), headers)
                response = conn.getresponse()
                body = response.read()
                assert response.status == status
                if status != 200:
                    assert not any(secret.encode() in body for secret in codes.values())
                    return {}
                result: dict[str, Any] = json.loads(body)
                return result
            finally:
                conn.close()

        call(
            "exchange",
            source="https://example.invalid",
            status=403,
            code=codes["alice"],
        )
        alice = call("exchange", code=codes["alice"])["token"]
        call("exchange", status=403, code=codes["alice"])
        robin = call("exchange", code=codes["robin"])["token"]
        bob = call("exchange", code=codes["bob"])["token"]
        request = {"goal": "Review billing", "pattern": "researcher"}
        call("preview", status=401, **request)
        call("preview", robin, 403, **request)
        call("preview", alice, 400, **request, tenant="blue")
        call("preview", alice, 400, goal="Review billing", pattern="shell")
        call("preview", alice, 400, goal="private", pattern="researcher")
        call("preview", alice, 400, goal=[], pattern="researcher")
        example = call("preview", alice, 200, **request)
        assert example["source"] == "sample-billing#1"
        assert call("list", alice)["runs"] == []
        call("list", status=401)
        call("list", alice, 400, tenant="blue")
        key = str(uuid4())
        call("submit", alice, 400, goal="read /tmp", key=key)
        call("submit", robin, 403, goal="Review access", key=key)
        uid = call("submit", alice, goal="Review access", key=key)["id"]
        assert call("preview", alice, 200, **request) == example
        call("step", bob, 404, id=uid, revision=0)
        call("step", alice, id=uid, revision=0)
        call("step", alice, 409, id=uid, revision=0)
        call("step", alice, id=uid, revision=2)
        call("decide", alice, 403, id=uid, revision=4, approved=True)
        call("decide", robin, 400, id=uid, revision=4, approved=1)
        assert (
            call("decide", robin, id=uid, revision=4, approved=False)["status"]
            == "denied"
        )
        call("branch", alice, 409, id=uid, key=str(uuid4()))
        assert call("list", bob)["runs"] == []
        call("logout", alice)
        call("list", alice, 401)
        call("preview", alice, 401, **request)


def test_expiry(monkeypatch: pytest.MonkeyPatch) -> None:
    with agent_lab.lab() as (_, sessions):
        now = agent_lab.monotonic()
        codes = sessions.issue()
        token = sessions.exchange("exchange", {"code": codes["alice"]})["token"]
        dispatch = sessions.authenticate(token)
        assert dispatch
        monkeypatch.setattr(agent_lab, "monotonic", lambda: now + 901)
        assert sessions.authenticate(token) is None
        with pytest.raises(PermissionError):
            dispatch("list", {})
        with pytest.raises(PermissionError):
            sessions.exchange("exchange", {"code": codes["robin"]})
