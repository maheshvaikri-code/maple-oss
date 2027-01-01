"""Verify the unified Studio launcher through its actual scoped HTTP listeners."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import sys
from typing import Any

import pytest

from tests import studio_lab
from tests.test_management_studio import request
from tests.test_studio_project_router import catalog
from tools import management_studio

_ROUTE = "/api/graph-lifecycle"
_HEADER = "X-Maple-Project"


def test_unified_delivery_scope_and_authority(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    if (
        not shutil.which("pg_ctl")
        or not shutil.which("initdb")
        or importlib.util.find_spec("pg8000") is None
        or getattr(os, "geteuid", lambda: 0)() == 0
    ):
        pytest.skip("requires unprivileged local PostgreSQL tools")
    ports: list[management_studio.StudioServer] = []
    listener = management_studio.StudioServer

    def capture(*args: Any, **kwargs: Any) -> management_studio.StudioServer:
        port = listener(*args, **kwargs)
        ports.append(port)
        return port

    def exercise() -> str:
        keys = json.loads(capsys.readouterr().out)
        author, reviewer = ports
        secret = keys["graphApprovalKey"]
        assert secret and secret != keys["approvalKey"]
        project = catalog(author)["projects"][0]
        env = project["environments"]
        dev = env["development"]["id"]
        stage = env["staging"]["id"]
        prod = env["production"]["id"]
        header = {_HEADER: dev}
        query = b'{"op":"overview"}'
        for port in ports:
            assert request(port, _ROUTE, query)[0] == 403
            assert request(port, _ROUTE, query, **{_HEADER: "unknown"})[0] == 403
            assert request(port, _ROUTE, query, Origin="null", **header)[0] == 403
            assert (
                request(port, "/api/graph-runtime", b'{"op":"catalog"}', **header)[0]
                == 403
            )
            status, raw = request(port, "/api/snapshot", **header)
            assert status == 200 and json.loads(raw)["graphLifecycle"]
            assert secret.encode() not in raw
            status, raw = request(port, _ROUTE, query, **header)
            assert status == 200 and secret.encode() not in raw
            assert json.loads(raw)["canSubmit"] is (port is author)
        propose = b'{"op":"propose","version":1}'
        assert request(reviewer, _ROUTE, propose, **header)[0] == 403
        decision = json.dumps(
            dict(
                op="decide", version=1, fingerprint="invalid", approve=True, key=secret
            )
        ).encode()
        assert request(author, _ROUTE, decision, **header)[0] == 403
        assert request(author, _ROUTE, query, **{_HEADER: stage})[0] == 403
        for scope in (stage, prod):
            catalog(
                author, op="select", scope=scope, revision=catalog(author)["revision"]
            )
            status, raw = request(author, "/api/snapshot", **{_HEADER: scope})
            assert status == 200 and bool(json.loads(raw).get("graphLifecycle")) is (
                scope == stage
            )
            status, raw = request(author, _ROUTE, query, **{_HEADER: scope})
            if scope == prod:
                assert status == 403
            else:
                assert status == 200 and json.loads(raw)["releases"] == []
        return ""

    monkeypatch.setattr(management_studio, "StudioServer", capture)
    monkeypatch.setattr(sys, "argv", ["studio_lab", "--unified"])
    monkeypatch.setattr("builtins.input", exercise)
    studio_lab.main()
