# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Synthetic cloud metadata contracts. No provider access."""

from copy import deepcopy
from typing import Dict, Tuple

import pytest

from maple.connect.contract import ConnectError
from maple.connect.data.cloud import PROFILES
from maple.connect.devops.profile import Data, Parts

_GCE = "/compute/v1/projects/demo/zones/us-west1-a/instances/web"
_VM = (
    "/subscriptions/sub/resourceGroups/rg/providers/"
    "Microsoft.Compute/virtualMachines/vm"
)

CASES: Dict[str, Tuple[Parts, Data]] = {
    "droplet": (("42",), {"droplet": {"id": 42, "vcpus": 2}}),
    "linode": (("43",), {"id": 43, "specs": {"vcpus": 4}}),
    "hetzner": (("44",), {"server": {"id": 44, "locked": False}}),
    "render": (("srv-web",), {"id": "srv-web", "type": "web_service"}),
    "netlify": (("site",), {"id": "site", "force_ssl": True}),
    "cloudflare": (
        ("zone",),
        {"success": True, "errors": [], "result": {"id": "zone", "paused": False}},
    ),
    "heroku": (("app",), {"id": "app", "maintenance": True}),
    "gce": (
        ("demo", "us-west1-a", "web"),
        {"selfLink": "https://www.googleapis.com" + _GCE, "deletionProtection": True},
    ),
    "azurevm": (
        ("sub", "rg", "vm"),
        {"id": _VM, "properties": {"provisioningState": "Succeeded"}},
    ),
    "nova": (("server",), {"server": {"id": "server", "status": "ACTIVE"}}),
    "scaleway": (
        ("fr-par-1", "vm"),
        {"server": {"zone": "fr-par-1", "id": "vm", "state": "running"}},
    ),
    "fastly": (("service",), {"id": "service", "paused": True}),
    "gcpproject": (("123",), {"name": "projects/123", "state": "ACTIVE"}),
    "pubsub": (
        ("demo", "jobs"),
        {"name": "projects/demo/topics/jobs", "state": "ACTIVE"},
    ),
    "cloudtasks": (
        ("demo", "us-west1", "jobs"),
        {"name": "projects/demo/locations/us-west1/queues/jobs", "state": "PAUSED"},
    ),
}

EXPECTED: Dict[str, Tuple[str, Data, str]] = {
    "droplet": ("/v2/droplets/42", {"vcpus": 2}, "droplet.vcpus"),
    "linode": ("/v4/linode/instances/43", {"vcpus": 4}, "specs.vcpus"),
    "hetzner": ("/v1/servers/44", {"locked": False}, "server.locked"),
    "render": ("/v1/services/srv-web", {"type": "web_service"}, "type"),
    "netlify": ("/api/v1/sites/site", {"force_ssl": True}, "force_ssl"),
    "cloudflare": ("/client/v4/zones/zone", {"paused": False}, "result.paused"),
    "heroku": ("/apps/app", {"maintenance": True}, "maintenance"),
    "gce": (
        _GCE + "?fields=selfLink,deletionProtection",
        {"deletion_protection": True},
        "deletionProtection",
    ),
    "azurevm": (
        _VM + "?api-version=2025-04-01",
        {"state": "Succeeded"},
        "properties.provisioningState",
    ),
    "nova": ("/v2.1/servers/server", {"state": "ACTIVE"}, "server.status"),
    "scaleway": (
        "/instance/v1/zones/fr-par-1/servers/vm",
        {"state": "running"},
        "server.state",
    ),
    "fastly": ("/service/service", {"paused": True}, "paused"),
    "gcpproject": ("/v3/projects/123?fields=name,state", {"state": "ACTIVE"}, "state"),
    "pubsub": (
        "/v1/projects/demo/topics/jobs?fields=name,state",
        {"state": "ACTIVE"},
        "state",
    ),
    "cloudtasks": (
        "/v2/projects/demo/locations/us-west1/queues/jobs?fields=name,state",
        {"state": "PAUSED"},
        "state",
    ),
}


@pytest.mark.parametrize("slug", CASES)
def test_cloud_wrong_target_and_error_rejected(slug: str) -> None:
    parts, raw = CASES[slug]
    project = PROFILES[slug].project
    for i in range(len(parts)):
        with pytest.raises(ConnectError):
            project(raw, parts[:i] + ("other",) + parts[i + 1 :])
    bad: Data
    for bad in ({}, dict(raw, error={}), dict(raw, errors=[{}])):
        with pytest.raises(ConnectError):
            project(bad, parts)


@pytest.mark.parametrize("slug", CASES)
def test_cloud_invalid_metadata_rejected(slug: str) -> None:
    parts, raw = CASES[slug]
    data = deepcopy(raw)
    target = data
    *keys, last = EXPECTED[slug][2].split(".")
    for key in keys:
        target = target[key]
    original = target[last]
    bad: object
    for bad in (
        None,
        {},
        "https://example.org",
        True if type(original) is int else 1,
        -1,
        2**63,
    ):
        target[last] = bad
        with pytest.raises(ConnectError):
            PROFILES[slug].project(data, parts)


@pytest.mark.parametrize("slug", PROFILES)
def test_cloud_exact_route_and_projection(slug: str) -> None:
    parts, raw = CASES[slug]
    path, expected, _ = EXPECTED[slug]
    profile = PROFILES[slug]
    assert profile.path.format(*parts) == path
    assert profile.project(dict(raw, description="private"), parts) == expected


def test_cloudflare_requires_success() -> None:
    parts, raw = CASES["cloudflare"]
    with pytest.raises(ConnectError):
        PROFILES["cloudflare"].project(dict(raw, success=False), parts)
