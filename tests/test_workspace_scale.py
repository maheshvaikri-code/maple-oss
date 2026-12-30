"""Guard the disposable scale lab and matched trial."""

from __future__ import annotations

import json
import os
import shutil
import socket
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pytest

from tests import workspace_scale_lab as lab
from tests import workspace_scale_trial as trial


@pytest.mark.parametrize("count", [0, -1, 4, True, 1.5])
def test_invalid_count_never_starts_database(
    count: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(lab, "cluster", lambda: pytest.fail("started database"))
    with pytest.raises(ValueError), lab.scaled(count):
        pytest.fail("launched")


def test_bad_stage_unwinds_started_processes(monkeypatch: pytest.MonkeyPatch) -> None:
    active = []

    @contextmanager
    def launch(*args: Any, **kwargs: Any) -> Iterator[dict[str, Any]]:
        active.append(args)
        try:
            yield {"node": "wrong"} if len(args) == 2 else {}
        finally:
            active.pop()

    monkeypatch.setattr(lab, "cluster", launch)
    monkeypatch.setattr(lab, "launch", launch)
    with pytest.raises(RuntimeError, match="worker"), lab.scaled(3):
        pytest.fail("published partial cluster")
    assert active == []


def test_failed_sample_is_counted(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*args: Any) -> None:
        raise TimeoutError

    monkeypatch.setattr(trial, "post", fail)
    report = trial.measure(({}, {}), 2)
    assert report["failures"] == 4 and report["completed"] == 0
    assert report["p95Ms"] is None


@pytest.mark.skipif(
    os.name != "posix"
    or sys.version_info < (3, 11)
    or not shutil.which("initdb")
    or os.geteuid() == 0,
    reason="unprivileged PostgreSQL lab required",
)
@pytest.mark.parametrize("count", [1, 3])
def test_real_scale_and_shutdown(count: int) -> None:
    pytest.importorskip("pg8000")
    with lab.scaled(count) as gateways:
        report = trial.measure(gateways, 2)
        assert report["failures"] == 0 and report["completed"] == 4
        assert 0 < report["p50Ms"] <= report["p95Ms"] <= report["p99Ms"]
    for gateway in gateways:
        with pytest.raises(ConnectionRefusedError):
            with socket.create_connection(
                ("127.0.0.1", urlsplit(gateway["url"]).port or 0), timeout=2
            ):
                pytest.fail("gateway still listening")


def test_remote_url_refused_before_http(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lab, "HTTPConnection", lambda *a, **kw: pytest.fail("sent key"))
    with pytest.raises(ValueError, match="Loopback"):
        lab.post(
            dict(
                url="http://example.invalid:50", tenants=dict(red=dict(alice="private"))
            ),
            "red",
            "/state",
            {},
        )


def test_installed_job_cannot_inject_lab_settings() -> None:
    job = json.loads((Path(__file__).parent / "installation" / "job.json").read_bytes())
    pod = job["spec"]["template"]["spec"]
    (container,) = pod["containers"]
    assert (
        not {"command", "args", "env", "envFrom", "volumeMounts", "ports"}
        & container.keys()
    )
    assert (
        not {"serviceAccount", "serviceAccountName", "imagePullSecrets", "hostAliases"}
        & pod.keys()
    )


@pytest.mark.parametrize("fault", ["tenant", "replay", "duplicates", "draft"])
def test_trial_rejects_bad_outcomes(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    def broken(
        gateway: dict[str, Any], tenant: str, path: str, body: dict[str, str]
    ) -> dict[str, Any]:
        if path == "/api/snapshot":
            return dict(summary=dict(count=2 if fault == "duplicates" else 1))
        question, source, draft = trial._CASES[tenant]
        item = dict(
            threadId="thread-0",
            runId="run-0",
            question=question,
            source=source,
            draft="wrong" if fault == "draft" else draft,
            steps=[dict(agent=node, passed=True) for node in lab.NODES],
            revision=1,
            status="draft",
        )
        if fault == "replay" and gateway["reader"] and path == "/work":
            item["revision"] = 2
        return dict(
            items=[item],
            runtime=dict(pending=None),
            tenant="blue" if fault == "tenant" else tenant,
        )

    monkeypatch.setattr(trial, "post", broken)
    with pytest.raises(RuntimeError):
        trial._sample((dict(reader=False), dict(reader=True)), "red", 0)
