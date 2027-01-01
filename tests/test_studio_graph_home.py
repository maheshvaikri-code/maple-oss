"""Real local graph history, approval isolation and staging handoff."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

import pytest

from tests import studio_lab
from tests.studio_graph_runtime_lab import _invoice
from tests.test_management_studio import request
from tests.test_studio_project_router import catalog
from tools import management_studio

pytestmark = pytest.mark.skipif(
    os.name != "posix", reason="requires private POSIX directory"
)


def test_private_graph_home_rejects_unsafe_paths(tmp_path: Path) -> None:
    from contextlib import ExitStack

    from tools._studio_graph_home import Home

    root = tmp_path / "home"
    root.mkdir(mode=0o700)
    alias = tmp_path / "alias"
    alias.symlink_to(root)
    with ExitStack() as stack:
        for path in (alias, tmp_path / "missing"):
            with pytest.raises((OSError, ValueError)):
                Home(path, stack)
        root.chmod(0o755)
        with pytest.raises((OSError, ValueError)):
            Home(root, stack)
        root.chmod(0o700)
        Home(root, stack)
        with pytest.raises((OSError, ValueError)):
            Home(root, stack)


def test_project_restart_and_transfer(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    if (
        not shutil.which("pg_ctl")
        or not shutil.which("initdb")
        or importlib.util.find_spec("pg8000") is None
        or os.geteuid() == 0
    ):
        pytest.skip("requires local unprivileged PostgreSQL tools")
    ports: list[management_studio.StudioServer] = []
    listener = management_studio.StudioServer

    def capture(*args: Any, **kwargs: Any) -> management_studio.StudioServer:
        port = listener(*args, **kwargs)
        ports.append(port)
        return port

    doc = _invoice().document
    doc["policy"]["tenant"] = "studio"
    doc["graph"]["nodes"]["prepare"]["writes"] = ["tag"]
    doc["graph"]["state"]["tag"] = "string"
    recipe: dict[str, Any] = dict(
        bindings=dict(prepare=dict(kind="fixed", values=dict(tag="pinned"))),
        suite=[
            dict(
                inputs={"amount": 7},
                expect={"receipt": "synthetic", "tag": "pinned"},
                contains={},
            )
        ],
    )
    first = True

    def exercise() -> str:
        keys = json.loads(capsys.readouterr().out)
        author, reviewer = ports
        env = catalog(author)["projects"][0]["environments"]
        dev = env["development"]["id"]
        stage = env["staging"]["id"]

        def send(
            op: str,
            *,
            review: bool = False,
            scope: str = dev,
            designer: bool = False,
            denied: bool = False,
            **fields: Any,
        ) -> dict[str, Any]:
            route = "/api/graph-designer" if designer else "/api/graph-lifecycle"
            status, raw = request(
                reviewer if review else author,
                route,
                json.dumps(dict(op=op, **fields)).encode(),
                **{"X-Maple-Project": scope},
            )
            assert status == (403 if denied else 200)
            assert keys["graphApprovalKey"].encode() not in raw
            return dict(json.loads(raw))

        initial = send("project-info")
        assert initial["persistent"] and initial["environment"] == "development"
        if not first:
            assert initial["draft"]["document"] == doc
            assert initial["notes"][0]["text"] == "Check this threshold"
            assert send("get", designer=True, version=1)["document"] == doc
            assert len(send("list", designer=True)["runs"]) == 1
            assert not send("overview")["releases"]
            assert not send("catalog")["deployments"]
            assert send("component-list", version=1)["suite"] == recipe["suite"]
            assert "error" in send("propose", version=1)
            assert send("project-retest", version=1)["evidence"]["passed"]
            assert any(e["action"] == "decide" for e in initial["history"])
            return ""
        assert send("save", designer=True, base=0, document=doc)["version"] == 1
        draft: dict[str, Any] = dict(revision=0, document=doc, base=1)
        send("project-draft", review=True, denied=True, **draft)
        assert send("project-draft", **draft)["revision"] == 1
        assert "error" in send("project-draft", **draft)
        assert "draft" not in send("project-info", review=True)
        send("project-note", review=True, text="Check this threshold", version=1)
        assert "error" in send("project-note", text=" ", version=1)
        assert "error" in send("project-publish", version=1)
        assert (
            send(
                "simulate",
                designer=True,
                version=1,
                inputs={"amount": 12500},
                outputs={
                    "prepare": {"tag": "pinned"},
                    "release": {"receipt": "synthetic"},
                },
                approve=False,
                fault=None,
            )["status"]
            == "interrupted"
        )
        assert send("component-test", version=1, revision=0, **recipe)["evidence"][
            "passed"
        ]
        release = send("propose", version=1)["releases"][0]
        assert "error" in send("project-publish", version=1)
        send(
            "decide",
            review=True,
            version=1,
            fingerprint=release["fingerprint"],
            approve=True,
            key=keys["graphApprovalKey"],
        )
        digest = send("project-publish", version=1)["digest"]
        catalog(author, op="select", scope=stage, revision=catalog(author)["revision"])
        assert send("project-info", scope=stage)["incoming"]["digest"] == digest
        assert "error" in send("project-import", scope=stage, digest="0" * 64, base=0)
        send(
            "project-import",
            scope=stage,
            review=True,
            denied=True,
            digest=digest,
            base=0,
        )
        assert (
            send("project-import", scope=stage, digest=digest, base=0)["version"] == 1
        )
        assert send("get", designer=True, scope=stage, version=1)["document"] == doc
        assert send("component-list", scope=stage, version=1)["evidence"]["passed"]
        assert "error" in send(
            "component-test", scope=stage, version=1, revision=1, bindings={}, suite=[]
        )
        assert not send("catalog", scope=stage)["deployments"]
        assert "error" in send("propose", scope=stage, version=1)
        assert "error" in send("project-import", scope=stage, digest=digest, base=1)
        return ""

    monkeypatch.setattr(management_studio, "StudioServer", capture)
    monkeypatch.setattr("builtins.input", exercise)
    with tempfile.TemporaryDirectory(dir="/tmp") as folder:
        monkeypatch.setattr(
            sys, "argv", ["studio_lab", "--unified", "--graph-home", folder]
        )
        studio_lab.main()
        ports.clear()
        first = False
        studio_lab.main()


def test_import_crash_recovers_pins_and_missing_store_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from contextlib import ExitStack
    from types import SimpleNamespace

    from tools._studio_ecosystem import Lab
    from tools._studio_graph_components import Components
    from tools._studio_graph_home import Home, _digest

    root = tmp_path / "private"
    root.mkdir(mode=0o700)
    doc = _invoice().document
    doc["policy"]["tenant"] = "studio"
    components = Components()
    runtime = SimpleNamespace(_bindings=lambda: components)
    lab = Lab(tmp_path, "org", "desk")
    source = SimpleNamespace(role="author", lab_graph=lab.graph_request)
    with ExitStack() as stack:
        home = Home(root, stack)
        project = home.bind(lab, "staging", runtime)
        active = SimpleNamespace(
            state="approved",
            admitting=True,
            running=True,
            item=SimpleNamespace(plan=SimpleNamespace(fingerprint="pin")),
        )
        home.live[_digest(["org", "desk", "development"])] = SimpleNamespace(
            _releases={1: active}
        )
        artifact = dict(document=doc, recipe={})
        digest = _digest(artifact)
        project.mail.save(
            dict(
                summary=dict(version=1, digest=digest, fingerprint="pin"),
                artifact=json.dumps(artifact),
            )
        )
        save = project.store.save

        def fail_after_commit(value: dict[str, Any]) -> None:
            if value.get("history"):
                raise OSError("synthetic loss")
            save(value)

        monkeypatch.setattr(project.store, "save", fail_after_commit)
        with pytest.raises(OSError, match="synthetic loss"):
            project.request(source, dict(op="project-import", digest=digest, base=0))
        assert (
            lab.graph_request(*lab.scope, "author", dict(op="get", version=1))[
                "document"
            ]
            == doc
        )
    with ExitStack() as stack:
        project = Home(root, stack).bind(lab, "staging", runtime)
        assert project.state["imports"] == {"1": digest}
        assert "error" in project.request(
            source,
            dict(op="component-test", version=1, revision=0, bindings={}, suite=[]),
        )
    store = root / _digest(["history", "org", "desk", "staging"]) / "workspace.json"
    database = root / _digest(["org", "desk", "staging"]) / "design.sqlite"
    backup = tmp_path / "saved-design"
    database.rename(backup)
    for _ in range(2):
        with ExitStack() as stack, pytest.raises(ValueError, match="Incomplete"):
            Home(root, stack).bind(lab, "staging", runtime)
        assert not database.exists()
    backup.rename(database)
    store.rename(tmp_path / "simulated-loss")
    with ExitStack() as stack, pytest.raises(ValueError, match="Incomplete"):
        Home(root, stack).bind(lab, "staging", runtime)
