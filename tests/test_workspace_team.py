"""Exercise real Workspace and Management Studio listeners across processes."""

from __future__ import annotations

import json
import os
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from typing import Any
from urllib.parse import urlsplit

import pytest

from tests.workspace_team_lab import cluster, launch


def call(
    url: str,
    key: str,
    path: str,
    body: dict[str, Any],
    expected: tuple[int, ...] = (200,),
) -> Any:
    __tracebackhide__ = True
    conn = HTTPConnection("127.0.0.1", urlsplit(url).port, timeout=12)
    try:
        conn.request(
            "POST",
            path,
            json.dumps(body),
            {
                "Authorization": "Bearer " + key,
                "Content-Type": "application/json",
                "Origin": url,
            },
        )
        res = conn.getresponse()
        assert res.status in expected
        raw = res.read()
        if res.status != 200:
            return res.status
        if path == "/turn":
            assert b"RUN_FINISHED" in raw
            return [json.loads(line[5:]) for line in raw.split(b"\n\n")[:-1]]
        return json.loads(raw)
    finally:
        conn.close()


@pytest.mark.skipif(
    os.name != "posix" or sys.version_info < (3, 11) or not shutil.which("initdb"),
    reason="private PostgreSQL tools required",
)
def test_gateways() -> None:
    if os.geteuid() == 0:
        pytest.skip("initdb needs unprivileged user")
    pytest.importorskip("pg8000")
    with cluster() as socket:
        with launch(socket, initialize=True) as a, launch(socket) as b:
            ar = a["tenants"]["red"]
            br = b["tenants"]["red"]
            blue = b["tenants"]["blue"]
            au, bu = a["url"], b["url"]
            run = dict(
                threadId="private-thread",
                runId="private-run",
                messages=[
                    dict(role="user", id="m", content="How do I reset my password?")
                ],
            )
            call(bu, ar["alice"], "/state", {}, (403,))
            call(au, ar["robin"], "/turn", run, (403,))
            call(au, ar["alice"], "/turn", dict(run, tenant="blue"), (400,))
            first = call(au, ar["alice"], "/turn", run)
            assert call(bu, br["bob"], "/turn", run) == first
            assert call(bu, br["bob"], "/state", {})["items"][0]["source"]
            assert not call(bu, blue["bob"], "/state", {})["items"]
            assert not call(bu, br["robin"], "/state", {})["items"]
            submit = dict(
                threadId="private-thread",
                action="submit",
                revision=1,
                draft="Private reply",
            )
            call(bu, blue["bob"], "/decision", submit, (409,))
            call(bu, br["bob"], "/decision", submit)
            approve = dict(threadId="private-thread", action="approve", revision=2)
            call(au, ar["alice"], "/decision", approve, (403,))
            with ThreadPoolExecutor(2) as pool:
                attempts = [
                    pool.submit(
                        call, url, team["robin"], "/decision", approve, (200, 409)
                    )
                    for url, team in [(au, ar), (bu, br)]
                ]
                results = [job.result() for job in attempts]
            assert results.count(409) == 1
            receipt = call(au, ar["alice"], "/state", {})["items"][0]["receipt"]
            assert receipt
            s = ar["studio"]
            call(au, s["key"], "/state", {}, (403,))
            call(s["url"], ar["robin"], "/api/snapshot", {}, (403,))
            call(s["url"], s["key"], "/api/decide", approve, (403,))
            report = call(s["url"], s["key"], "/api/snapshot", {})
            assert report["tenant"] == "red"
            assert report["summary"]["count"] == 3
            assert report["summary"]["costNusd"] is None
            assert [e["action"] for e in report["events"]] == [
                "approve",
                "submit",
                "turn",
            ]
            assert len({e["trace"] for e in report["events"]}) == 1
            serialized = json.dumps(report)
            assert not any(
                value in serialized
                for value in (
                    "Private reply",
                    "private-thread",
                    "private-run",
                    "password",
                    receipt,
                )
            )
            other = blue["studio"]
            assert not call(other["url"], other["key"], "/api/snapshot", {})["events"]
        with launch(socket) as reopened:
            red = reopened["tenants"]["red"]
            saved = call(reopened["url"], red["alice"], "/state", {})
            assert saved["items"][0]["receipt"] == receipt
            call(reopened["url"], red["robin"], "/decision", approve, (409,))
