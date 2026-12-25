# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Synthetic source and issue tracker contracts."""

from typing import Dict, Tuple

import pytest

from maple.connect.contract import ConnectError
from maple.connect.devops.profile import Data, Parts
from maple.connect.devops.source import PROFILES

_UUID = "12345678-1234-4321-8123-123456789abc"
_REPO = ("acme", "kit")
CASES: Dict[str, Tuple[Parts, Data]] = {
    "github": (_REPO, {"full_name": "acme/kit", "private": False, "archived": True}),
    "gitlab": (("23",), {"id": 23, "archived": False}),
    "bitbucket": (_REPO, {"full_name": "acme/kit", "is_private": True}),
    "jira": (
        ("DEV-1",),
        {"key": "DEV-1", "fields": {"status": {"statusCategory": {"key": "done"}}}},
    ),
    "azuredevops": (
        ("acme", _UUID),
        {
            "id": _UUID,
            "state": "wellFormed",
            "url": f"https://dev.azure.com/acme/_apis/projects/{_UUID}",
        },
    ),
    "gitea": (_REPO, {"full_name": "acme/kit", "private": True, "archived": False}),
    "forgejo": (_REPO, {"full_name": "acme/kit", "private": False, "archived": False}),
    "redmine": (("7",), {"issue": {"id": 7, "done_ratio": 60}}),
}


@pytest.mark.parametrize("slug", CASES)
def test_invalid_response(slug: str) -> None:
    project = PROFILES[slug].project
    parts, raw = CASES[slug]
    for index in range(len(parts)):
        with pytest.raises(ConnectError):
            project(raw, parts[:index] + ("other",) + parts[index + 1 :])
    for key in raw:
        with pytest.raises(ConnectError):
            project(dict(raw, **{key: None}), parts)
    for error in ("message", "error", "errors", "errorMessages"):
        with pytest.raises(ConnectError):
            project(dict(raw, **{error: "private"}), parts)


@pytest.mark.parametrize(
    "slug, path, expected",
    [
        ("github", "/repos/acme/kit", {"private": False, "archived": True}),
        ("gitlab", "/api/v4/projects/23", {"archived": False}),
        ("bitbucket", "/2.0/repositories/acme/kit", {"private": True}),
        ("jira", "/rest/api/3/issue/DEV-1?fields=status", {"category": "done"}),
        (
            "azuredevops",
            f"/acme/_apis/projects/{_UUID}?api-version=7.1",
            {"state": "wellFormed"},
        ),
        ("gitea", "/api/v1/repos/acme/kit", {"private": True, "archived": False}),
        ("forgejo", "/api/v1/repos/acme/kit", {"private": False, "archived": False}),
        ("redmine", "/issues/7.json", {"done_ratio": 60}),
    ],
)
def test_metadata(slug: str, path: str, expected: Data) -> None:
    parts, raw = CASES[slug]
    profile = PROFILES[slug]
    assert profile.path.format(*parts) == path
    assert profile.project(dict(raw, description="private"), parts) == expected


@pytest.mark.parametrize("ratio", [-1, 101, True, "0"])
def test_reject_invalid_progress(ratio: object) -> None:
    with pytest.raises(ConnectError):
        PROFILES["redmine"].project({"issue": {"id": 7, "done_ratio": ratio}}, ("7",))


@pytest.mark.parametrize(
    "slug, bad",
    [
        ("jira", {"fields": {"status": {"statusCategory": {"key": "arbitrary text"}}}}),
        ("azuredevops", {"state": "arbitrary text"}),
        ("github", {"private": 1}),
        ("gitlab", {"id": "23"}),
    ],
)
def test_malformed_metadata(slug: str, bad: Data) -> None:
    parts, raw = CASES[slug]
    with pytest.raises(ConnectError):
        PROFILES[slug].project({**raw, **bad}, parts)


def test_azure_requires_project_uuid() -> None:
    raw = {
        "id": "kit",
        "url": "https://dev.azure.com/acme/_apis/projects/kit",
        "state": "new",
    }
    with pytest.raises(ConnectError):
        PROFILES["azuredevops"].project(raw, ("acme", "kit"))
