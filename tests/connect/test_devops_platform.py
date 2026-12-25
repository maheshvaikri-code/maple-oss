# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Synthetic platform contracts. Never contact the providers."""

from copy import deepcopy
from typing import Dict, Tuple

import pytest

from maple.connect.contract import ConnectError
from maple.connect.devops.platform import PROFILES
from maple.connect.devops.profile import Data, Parts

CASES: Dict[str, Tuple[Parts, Data]] = {
    "kubernetes": (
        ("prod", "web"),
        {
            "kind": "Scale",
            "apiVersion": "autoscaling/v1",
            "metadata": {"namespace": "prod", "name": "web"},
            "status": {"replicas": 0},
        },
    ),
    "docker": (("team", "web"), {"namespace": "team", "name": "web", "pull_count": 13}),
    "terraform": (
        ("ws-123",),
        {
            "data": {
                "type": "workspaces",
                "id": "ws-123",
                "attributes": {"locked": False},
            }
        },
    ),
    "grafana": (
        ("default", "ops"),
        {
            "kind": "Dashboard",
            "apiVersion": "dashboard.grafana.app/v1",
            "metadata": {"namespace": "default", "name": "ops", "generation": 2},
        },
    ),
    "sentry": (
        ("team", "web"),
        {
            "organization": {"slug": "team"},
            "slug": "web",
            "isPublic": False,
        },
    ),
    "npm": (("widget",), {"name": "widget", "version": "2.0.0-rc.1"}),
    "pypi": (
        ("Widget", "2.0"),
        {"info": {"name": "Widget", "version": "2.0", "yanked": True}},
    ),
    "crates": (
        ("widget", "2.0.0"),
        {"version": {"crate": "widget", "num": "2.0.0", "yanked": False}},
    ),
    "rubygems": (("widget",), {"name": "widget", "version": "2.0.0"}),
}

EXPECTED: Dict[str, Tuple[str, Data, str]] = {
    "kubernetes": (
        "/apis/apps/v1/namespaces/prod/deployments/web/scale",
        {"replicas": 0},
        "status.replicas",
    ),
    "docker": (
        "/v2/namespaces/team/repositories/web",
        {"pull_count": 13},
        "pull_count",
    ),
    "terraform": (
        "/api/v2/workspaces/ws-123",
        {"locked": False},
        "data.attributes.locked",
    ),
    "grafana": (
        "/apis/dashboard.grafana.app/v1/namespaces/default/dashboards/ops",
        {"generation": 2},
        "metadata.generation",
    ),
    "sentry": ("/api/0/projects/team/web/", {"is_public": False}, "isPublic"),
    "npm": ("/widget/latest", {"version": "2.0.0-rc.1"}, "version"),
    "pypi": (
        "/pypi/Widget/2.0/json",
        {"version": "2.0", "yanked": True},
        "info.yanked",
    ),
    "crates": (
        "/api/v1/crates/widget/2.0.0",
        {"version": "2.0.0", "yanked": False},
        "version.yanked",
    ),
    "rubygems": ("/api/v1/gems/widget.json", {"version": "2.0.0"}, "version"),
}


@pytest.mark.parametrize("slug", PROFILES)
def test_reject_wrong_resource_and_errors(slug: str) -> None:
    parts, data = CASES[slug]
    project = PROFILES[slug].project
    for i in range(len(parts)):
        with pytest.raises(ConnectError):
            project(data, parts[:i] + ("other",) + parts[i + 1 :])
    for key in ("error", "errors"):
        with pytest.raises(ConnectError):
            project({**data, key: "denied"}, parts)


@pytest.mark.parametrize("slug", PROFILES)
def test_reject_malformed_metadata(slug: str) -> None:
    parts, data = CASES[slug]
    path = EXPECTED[slug][2].split(".")
    malformed = deepcopy(data)
    target = malformed
    for key in path[:-1]:
        target = target[key]
    value = target.pop(path[-1])
    with pytest.raises(ConnectError):
        PROFILES[slug].project(malformed, parts)
    for invalid in (
        None,
        {"bad": 1},
        1 if isinstance(value, bool) else True,
        -1,
        "https://example.org",
    ):
        target[path[-1]] = invalid
        with pytest.raises(ConnectError):
            PROFILES[slug].project(malformed, parts)


@pytest.mark.parametrize("slug", PROFILES)
def test_platform_projection(slug: str) -> None:
    parts, data = CASES[slug]
    path, expected, _ = EXPECTED[slug]
    profile = PROFILES[slug]
    assert profile.path.format(*parts) == path
    assert profile.project({**data, "private": "omit"}, parts) == expected


def test_all_platform_profiles_have_fixtures() -> None:
    assert PROFILES.keys() == CASES.keys() == EXPECTED.keys()


@pytest.mark.parametrize(
    "provider,limit", [("kubernetes", 2**31), ("docker", 2**63), ("grafana", 2**63)]
)
def test_platform_integer_bounds(provider: str, limit: int) -> None:
    parts, raw = CASES[provider]
    data = deepcopy(raw)
    path = EXPECTED[provider][2].split(".")
    target = data
    for component in path[:-1]:
        target = target[component]
    target[path[-1]] = limit - 1
    assert limit - 1 in PROFILES[provider].project(data, parts).values()
    target[path[-1]] = limit
    with pytest.raises(ConnectError):
        PROFILES[provider].project(data, parts)
