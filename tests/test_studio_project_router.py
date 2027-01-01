"""Project selection, independent listener authorization and real SQL boundaries."""

import importlib.util
import json
import os
import shutil
import tempfile
from contextlib import ExitStack
from pathlib import Path
from typing import Any

import pytest

from tests.test_management_studio import request
from tests.test_studio_ecosystem import serve
from tools._studio_ecosystem import Lab
from tools._studio_project_router import Router
from tools._studio_projects import Projects
from tools.management_studio import StudioServer
from tools.studio_projects import connect, listen

pytestmark = pytest.mark.skipif(os.name != "posix", reason="private Studio catalog")


def catalog(host: StudioServer, **body: Any) -> dict[str, Any]:
    status, raw = request(host, "/api/projects", json.dumps(body).encode())
    assert status == 200, (status, raw)
    return dict(json.loads(raw))


def test_project_header_does_not_grant_or_create_access(tmp_path: Path) -> None:
    with ExitStack() as stack:
        lab = Lab(tmp_path, "org", "desk")
        directory = Projects(tmp_path / "data", lab=True, org="org", name="desk")
        stack.callback(directory.close)

        def unexpected(*args: str) -> Any:
            pytest.fail("unexpected provisioning")

        router = Router(directory, unexpected)
        author = stack.enter_context(serve(lab))
        reviewer = stack.enter_context(serve(lab, "reviewer"))
        router.attach(author)
        router.attach(reviewer)
        body = dict(op="create", org="org", name="Private", revision=0)
        assert request(reviewer, "/api/projects", json.dumps(body).encode())[0] == 403
        state = catalog(author, **body)
        assert request(author, "/api/projects", json.dumps(body).encode())[0] == 409
        private = state["projects"][1]["environments"]["development"]["id"]
        for port in (author, reviewer):
            for scope in ("bad", private):
                assert (
                    request(
                        port, "/api/ecosystem", b"{}", **{"X-Maple-Project": scope}
                    )[0]
                    == 403
                )
        assert (
            request(
                reviewer,
                "/api/projects",
                json.dumps(dict(op="select", scope=private, revision=1)).encode(),
            )[0]
            == 403
        )
        assert request(author, "/api/projects", Origin="null")[0] == 403
        assert (
            request(author, "/api/projects", Authorization="Bearer " + reviewer.token)[
                0
            ]
            == 403
        )
        catalog(
            author,
            op="quota",
            scope=directory.default,
            paused=True,
            limit=14,
            revision=1,
        )
        assert lab.request("org", "desk", "author", {})["settings"]["paused"] is True
        assert (
            catalog(reviewer)["projects"][0]["environments"]["development"]["limit"]
            == 14
        )


def test_lab_capacity_refuses_provisioning_without_changing_selection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(Router, "CAPACITY", 1)
    with ExitStack() as stack:
        projects = Projects(tmp_path / "projects", lab=True, org="org", name="desk")
        stack.callback(projects.close)

        def unexpected(*args: str) -> Any:
            pytest.fail("unexpected provisioning")

        router = Router(projects, unexpected)
        host = stack.enter_context(serve(Lab(tmp_path, "org", "desk")))
        router.attach(host)
        state = catalog(host)
        environments = state["projects"][0]["environments"]
        assert environments["development"]["available"]
        assert environments["staging"]["capacityReached"]
        intent = dict(op="select", scope=environments["staging"]["id"], revision=0)
        assert request(host, "/api/projects", json.dumps(intent).encode())[0] == 409
        assert catalog(host)["last"] == projects.default


@pytest.mark.skipif(
    importlib.util.find_spec("pg8000") is None
    or not shutil.which("initdb")
    or not shutil.which("pg_ctl")
    or getattr(os, "geteuid", lambda: 0)() == 0,
    reason="private local PostgreSQL tools required",
)
def test_local_sql_reopen_and_revoke(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tests.studio_lab import _cluster, prepare

    with ExitStack() as databases:
        short = databases.enter_context(tempfile.TemporaryDirectory(prefix="sp-"))
        owner = _cluster(Path(short) / "db", databases)
        prepare(owner, databases)
        for suffix, value in dict(
            PG_USER="author",
            REVIEW_USER="reviewer",
            REPORT_USER="reporter",
            RUNTIME_USER="observer",
            PG_DATABASE="postgres",
            RUNTIME_DATABASE="workflows",
            PG_SOCKET=owner.unix_sock,
            RUNTIME_SOCKET=owner.unix_sock,
        ).items():
            monkeypatch.setenv("MAPLE_" + suffix, str(value))
        for kind in ("PG", "RUNTIME"):
            monkeypatch.delenv(f"MAPLE_{kind}_HOST", raising=False)
        binding = [["northstar", "procurement", "development", "postgres", "workflows"]]
        root = tmp_path / "catalog"
        for initial in (True, False):
            with ExitStack() as stack:
                router = connect(root, binding, stack)
                hosts = listen(router, stack)
                author, reviewer = hosts["author"], hosts["reviewer"]
                state = catalog(author)
                project = state["projects"][0]["id"]
                scope = state["active"]
                fields = {"X-Maple-Project": scope}
                if initial:
                    assert catalog(reviewer)["projects"] == []
                    assert request(reviewer, "/api/snapshot", **fields)[0] == 403
                    catalog(
                        author,
                        op="member",
                        project=project,
                        revision=state["revision"],
                        reviewer=True,
                    )
                assert catalog(reviewer)["active"] == scope
                status, data = request(reviewer, "/api/snapshot", **fields)
                assert status == 200 and json.loads(data)["role"] == "reader"
                for route in (
                    "propose",
                    "decide",
                    "sandbox",
                    "lab-review",
                    "submissions",
                ):
                    assert request(author, "/api/" + route, **fields)[0] == 403
                source = router.sources[scope]["author"]
                for db in (source._operator, source._reporting, source._runtime):
                    with db._transaction() as cur:
                        cur.execute("SHOW transaction_read_only")
                        assert cur.fetchone()[0] == "on"
                if not initial:
                    catalog(
                        author,
                        op="member",
                        project=project,
                        revision=state["revision"],
                        reviewer=False,
                    )
                    assert request(reviewer, "/api/snapshot", **fields)[0] == 403
