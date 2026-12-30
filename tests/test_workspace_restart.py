"""Crash a dedicated launcher twice and verify decisions over its real socket."""

import json
import os
import select
import subprocess
import sys
from contextlib import contextmanager
from http.client import HTTPConnection
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import urlsplit

import pytest


@contextmanager
def launcher(directory: Path) -> Iterator[dict[str, str]]:
    with subprocess.Popen(
        [sys.executable, "-m", "tools.workspace", "--store", str(directory)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ) as child:
        try:
            assert child.stdout and select.select([child.stdout], [], [], 15)[0]
            line = child.stdout.readline()
            assert line, "launcher refused store"
            yield json.loads(line)
        finally:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=5)


def call(
    config: dict[str, str],
    path: str,
    body: dict[str, Any],
    role: str = "author",
    status: int = 200,
) -> Any:
    conn = HTTPConnection("127.0.0.1", urlsplit(config["url"]).port, timeout=5)
    try:
        conn.request(
            "POST",
            path,
            json.dumps(body),
            {
                "Authorization": "Bearer " + config[role],
                "Content-Type": "application/json",
            },
        )
        res = conn.getresponse()
        assert res.status == status
        raw = res.read()
        if path == "/turn":
            assert b"RUN_FINISHED" in raw
            return None
        return json.loads(raw)
    finally:
        conn.close()


@pytest.mark.skipif(os.name != "posix", reason="persistent lab requires POSIX")
def test_process_loss(tmp_path: Path) -> None:
    store = tmp_path / "private"
    store.mkdir(mode=0o700)
    question = dict(
        threadId="t",
        runId="r",
        messages=[dict(role="user", id="u", content="Where is my order?")],
    )
    follow = dict(
        question,
        runId="next",
        parentRunId="r",
        messages=[dict(role="user", id="v", content="Can I return it?")],
    )
    approve = dict(action="approve", threadId="t", revision=3)
    with launcher(store) as first:
        call(first, "/turn", question)
        call(first, "/turn", follow)
        call(
            first,
            "/decision",
            dict(
                action="submit",
                threadId="t",
                revision=2,
                draft="Return within 30 days.",
            ),
        )
    with launcher(store) as second:
        for role in ("author", "reviewer"):
            assert first[role] != second[role]
            call(dict(second, old=first[role]), "/state", {}, "old", 403)
        (pending,) = call(second, "/state", {}, "reviewer")["items"]
        assert (
            pending["status"] == "pending"
            and pending["draft"] == "Return within 30 days."
        )
        (done,) = call(second, "/decision", approve, "reviewer")["items"]
        assert done["receipt"]
    with launcher(store) as third:
        call(third, "/decision", approve, "reviewer", 409)
        call(third, "/turn", follow)
        assert call(third, "/state", {}, "reviewer")["items"] == [done]
        (saved,) = call(third, "/state", {})["items"]
        assert saved["history"][0]["question"] == "Where is my order?"
        assert saved["receipt"] == done["receipt"]
    for path in store.iterdir():
        if path.is_file():
            raw = path.read_bytes()
            assert all(
                c[r].encode() not in raw
                for c in (first, second, third)
                for r in ("author", "reviewer")
            )
