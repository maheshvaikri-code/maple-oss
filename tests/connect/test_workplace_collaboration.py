# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Synthetic collaboration resource and field checks."""

from copy import deepcopy
from typing import Dict, Tuple

import pytest

from maple.connect.contract import ConnectError
from maple.connect.devops.profile import Data, Parts
from maple.connect.workplace.collaboration import PROFILES

CASES: Dict[str, Tuple[Parts, Data]] = {
    "googlemeet": (
        ("abc",),
        {"name": "spaces/abc", "config": {"accessType": "TRUSTED"}},
    ),
    "googleclassroom": (("7",), {"id": "7", "courseState": "ACTIVE"}),
    "basecamp": (("42", "7"), {"id": 7, "status": "archived"}),
    "notion": (("abc",), {"object": "page", "id": "abc", "in_trash": False}),
    "confluence": (("7",), {"id": "7", "status": "current"}),
    "coda": (("abc",), {"type": "folder", "id": "abc", "canEdit": False}),
    "canva": (("abc",), {"design": {"id": "abc", "page_count": 5}}),
    "canvaslms": (("7",), {"id": 7, "workflow_state": "available"}),
    "openproject": (("7",), {"id": 7, "active": True}),
    "wordpress": (("7",), {"id": 7, "status": "draft"}),
    "blogger": (("7",), {"id": "7", "posts": {"totalItems": 3}}),
    "webflow": (("abc",), {"id": "abc", "dataCollectionEnabled": False}),
}
_EXPECTED: Dict[str, Tuple[str, Data, str, object]] = {
    "googlemeet": (
        "meet.googleapis.com/v2/spaces/abc?fields=name,config/accessType",
        {"access": "TRUSTED"},
        "config.accessType",
        "PUBLIC",
    ),
    "googleclassroom": (
        "classroom.googleapis.com/v1/courses/7?fields=id,courseState",
        {"state": "ACTIVE"},
        "courseState",
        "custom",
    ),
    "basecamp": (
        "3.basecampapi.com/42/projects/7.json",
        {"status": "archived"},
        "status",
        "other",
    ),
    "notion": ("api.notion.com/v1/pages/abc", {"in_trash": False}, "in_trash", 0),
    "confluence": ("/wiki/api/v2/spaces/7", {"status": "current"}, "status", "custom"),
    "coda": ("coda.io/apis/v1/folders/abc", {"editable": False}, "canEdit", 0),
    "canva": (
        "api.canva.com/rest/v1/designs/abc",
        {"page_count": 5},
        "design.page_count",
        10001,
    ),
    "canvaslms": (
        "/api/v1/courses/7",
        {"state": "available"},
        "workflow_state",
        "other",
    ),
    "openproject": ("/api/v3/projects/7", {"active": True}, "active", 1),
    "wordpress": (
        "/wp-json/wp/v2/posts/7?_fields=id,status",
        {"status": "draft"},
        "status",
        "custom",
    ),
    "blogger": (
        "www.googleapis.com/blogger/v3/blogs/7?fields=id,posts/totalItems",
        {"post_count": 3},
        "posts.totalItems",
        -1,
    ),
    "webflow": (
        "api.webflow.com/v2/sites/abc",
        {"data_collection": False},
        "dataCollectionEnabled",
        0,
    ),
}


@pytest.mark.parametrize("name", CASES)
def test_contract(name: str) -> None:
    parts, reply = CASES[name]
    p = PROFILES[name]
    target, result, _, _bad = _EXPECTED[name]
    assert p.host + p.path.format(*parts) == target
    assert p.auth == (
        "basic" if name in ("wordpress", "openproject", "confluence") else "bearer"
    )
    assert p.project(dict(reply, body="private"), parts) == result
    with pytest.raises(ConnectError):
        p.project(reply, (*parts[:-1], "99"))


@pytest.mark.parametrize("name", CASES)
def test_bad_field(name: str) -> None:
    parts, reply = CASES[name]
    data = deepcopy(reply)
    field, invalid = _EXPECTED[name][2:]
    target = data
    *parents, key = field.split(".")
    for parent in parents:
        target = target[parent]
    for bad in (invalid, None, {}, []):
        target[key] = bad
        with pytest.raises(ConnectError):
            PROFILES[name].project(data, parts)
    del target[key]
    with pytest.raises(ConnectError):
        PROFILES[name].project(data, parts)


def test_required_headers() -> None:
    assert PROFILES["notion"].headers == (("Notion-Version", "2026-03-11"),)
    assert PROFILES["openproject"].headers == (("Accept", "application/hal+json"),)
