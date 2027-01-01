"""Exercise both authenticated Studio ports against one managed lab."""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from tests.test_management_studio import request
from tests.test_studio_ecosystem import serve, submit
from tools._studio_ecosystem import Lab
from tools.management_studio import StudioServer

pytestmark = pytest.mark.skipif(os.name != "posix", reason="private Studio lab")
_ROUTE = "/api/agent-fleet"
_CONFIG = dict(
    name="Desk",
    pattern="researcher",
    model="concise",
    tool="lookup",
    skill="summarize",
    knowledge="access",
    memory="session",
    guardrail="citations",
    prompt="Review {topic}",
)


def command(op: str, revision: int, key: str = "", **fields: Any) -> bytes:
    return json.dumps(dict(op=op, revision=revision, id=key, fields=fields)).encode()


def snapshot(host: StudioServer, body: bytes = b"{}") -> dict[str, Any]:
    status, raw = request(host, _ROUTE, body)
    assert status == 200
    return dict(json.loads(raw))


def test_agent_port_is_opt_in() -> None:
    with serve(None) as host:
        assert snapshot(host)["available"] is False
        assert request(host, _ROUTE, command("create", 0, **_CONFIG))[0] == 403


def test_authority_release_and_shared_budget(tmp_path: Path) -> None:
    lab = Lab(tmp_path, "org", "desk")
    with serve(lab) as host, serve(lab, "reviewer") as reviewer:
        for port in (host, reviewer):
            setattr(port.data, "lab_fleet", lab.fleet_request)
        assert snapshot(host)["agents"] == []
        create = command("create", 0, **_CONFIG)
        assert request(host, _ROUTE, create, Origin="null")[0] == 403
        assert (
            request(host, _ROUTE, create, Authorization="Bearer " + reviewer.token)[0]
            == 403
        )
        assert request(reviewer, _ROUTE, create)[0] == 403
        assert request(host, _ROUTE, b"x" * 16385)[0] == 400
        assert request(host, _ROUTE, b'{"op":"create","op":"save"}')[0] == 400
        with ThreadPoolExecutor(2) as pool:
            statuses = list(
                pool.map(lambda _: request(host, _ROUTE, create)[0], range(2))
            )
        assert sorted(statuses) == [200, 409]
        agent_id = snapshot(host)["agents"][0]["id"]
        test = command("test", 1, agent_id, topic="access")
        submit(lab, 0, "settings", limit=1, paused=True)
        assert request(host, _ROUTE, test)[0] == 409
        submit(lab, 1, "settings", limit=1, paused=False)
        check = snapshot(host, test)
        assert check["limits"]["used"] == 1 and check["agents"][0]["test"]["passed"]
        stage = command("stage", 2, agent_id, replicas=1)
        assert request(host, _ROUTE, stage)[0] == 409
        submit(lab, 2, "settings", limit=32, paused=False)
        submit(lab, 3, "feature", name="staging", enabled=False)
        assert request(host, _ROUTE, stage)[0] == 409
        submit(lab, 4, "feature", name="staging", enabled=True)
        snapshot(host, stage)
        snapshot(host, command("submit", 3, agent_id, replicas=2))
        approve = command("decide", 4, agent_id, approve=True)
        assert request(host, _ROUTE, approve)[0] == 403
        assert request(host, _ROUTE, command("promote", 4, agent_id))[0] == 409
        report = snapshot(reviewer, approve)
        assert not report["agents"][0]["test"].get("output")
        assert request(reviewer, _ROUTE, approve)[0] == 409
        assert request(reviewer, _ROUTE, command("promote", 5, agent_id))[0] == 403
        release = snapshot(host, command("promote", 5, agent_id))
        assert release["agents"][0]["release"]["replicas"] == 2
        assert release["limits"]["used"] == 3
        assert lab.request("org", "desk", "author", {})["settings"]["used"] == 3
        assert request(host, _ROUTE, command("promote", 6, agent_id))[0] == 409
        with pytest.raises(PermissionError):
            lab.fleet_request("other", "desk", "author", {})
