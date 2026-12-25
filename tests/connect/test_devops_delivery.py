# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Synthetic responses for the read-only delivery profiles."""

from typing import Dict, Tuple

import pytest

from maple.connect.contract import ConnectError
from maple.connect.devops.delivery import PROFILES
from maple.connect.devops.profile import Data, Parts

_WORKFLOW = "fe580fb8-ad26-44b8-b2ab-4be026f7babc"
CASES: Dict[str, Tuple[Parts, Data]] = {
    "jenkins": (
        ("unit", "7"),
        {
            "number": 7,
            "url": "https://ci.example/job/unit/7/",
            "building": False,
            "result": "SUCCESS",
        },
    ),
    "buildkite": (
        ("org", "ci", "8"),
        {
            "number": 8,
            "url": "https://api.buildkite.com/v2/organizations/org"
            "/pipelines/ci/builds/8",
            "state": "passed",
        },
    ),
    "circleci": ((_WORKFLOW,), {"id": _WORKFLOW, "status": "success"}),
    "travisci": (("102",), {"id": 102, "state": "failed"}),
    "teamcity": (("103",), {"id": 103, "state": "finished", "status": "FAILURE"}),
    "drone": (
        ("org", "repo", "9", "123"),
        {"number": 9, "repo_id": 123, "status": "pending"},
    ),
    "argocd": (
        ("store",),
        {"metadata": {"name": "store"}, "status": {"sync": {"status": "Synced"}}},
    ),
    "vercel": (("dpl_abc",), {"id": "dpl_abc", "readyState": "READY"}),
}

_EXPECTED = {
    "jenkins": (
        "/job/unit/7/api/json?tree=number,building,result,url",
        "basic",
        {"building": False, "result": "SUCCESS"},
    ),
    "buildkite": (
        "/v2/organizations/org/pipelines/ci/builds/8?exclude_jobs=true",
        "bearer",
        {"state": "passed"},
    ),
    "circleci": (
        f"/api/v2/workflow/{_WORKFLOW}",
        "circle-token",
        {"status": "success"},
    ),
    "travisci": ("/build/102", "token", {"state": "failed"}),
    "teamcity": (
        "/app/rest/builds/id:103?fields=id,state,status",
        "bearer",
        {"state": "finished", "status": "FAILURE"},
    ),
    "drone": ("/api/repos/org/repo/builds/9", "bearer", {"status": "pending"}),
    "argocd": ("/api/v1/applications/store", "bearer", {"sync": "Synced"}),
    "vercel": ("/v13/deployments/dpl_abc", "bearer", {"readyState": "READY"}),
}


@pytest.mark.parametrize("name", CASES)
def test_rejects_wrong_target_and_malformed_fields(name: str) -> None:
    parts, raw = CASES[name]
    project = PROFILES[name].project
    # Drone echoes repository ID and number only.
    for index in range(2 if name == "drone" else 0, len(parts)):
        with pytest.raises(ConnectError):
            project(raw, parts[:index] + ("other",) + parts[index + 1 :])
    for key in raw:
        with pytest.raises(ConnectError):
            project({**raw, key: []}, parts)
        with pytest.raises(ConnectError):
            project({k: v for k, v in raw.items() if k != key}, parts)
    with pytest.raises(ConnectError):
        project({**raw, "error": "failed"}, parts)


@pytest.mark.parametrize("name", CASES)
def test_fixed_get_and_minimal_projection(name: str) -> None:
    parts, raw = CASES[name]
    path, auth, expected = _EXPECTED[name]
    profile = PROFILES[name]
    assert profile.path.format(*parts) == path
    assert profile.auth == auth
    assert profile.project({**raw, "env": {"private": "hidden"}}, parts) == expected


def test_headers_and_ongoing_builds() -> None:
    assert PROFILES["travisci"].headers == (("Travis-API-Version", "3"),)
    parts, raw = CASES["jenkins"]
    assert PROFILES["jenkins"].project(
        {**raw, "building": True, "result": None}, parts
    ) == {"building": True}
    assert PROFILES["teamcity"].project({"id": 103, "state": "queued"}, ("103",)) == {
        "state": "queued"
    }


def test_malformed_url_and_unknown_state_fail_closed() -> None:
    parts, raw = CASES["jenkins"]
    with pytest.raises(ConnectError):
        PROFILES["jenkins"].project(
            {**raw, "url": "https://[broken/job/unit/7/"}, parts
        )
    parts, raw = CASES["vercel"]
    with pytest.raises(ConnectError):
        PROFILES["vercel"].project({**raw, "readyState": "raw provider text"}, parts)
