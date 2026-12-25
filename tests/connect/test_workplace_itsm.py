# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Synthetic service desk, incident and uptime contracts."""

from copy import deepcopy
from typing import Dict, Tuple

import pytest

from maple.connect.contract import ConnectError
from maple.connect.devops.profile import Data, Parts
from maple.connect.workplace.itsm import PROFILES

_SYS = "1234abcd" * 4
CASES: Dict[str, Tuple[Parts, Data]] = {
    "betterstack": (
        ("15",),
        {
            "data": {
                "id": "15",
                "type": "status_page",
                "attributes": {"published": True},
            }
        },
    ),
    "chatwoot": (("3", "7"), {"account_id": 3, "id": 7, "status": "pending"}),
    "freescout": (("8",), {"id": 8, "status": "active"}),
    "freshservice": (("9",), {"ticket": {"id": 9, "priority": 3}}),
    "front": (("cnv_abc",), {"id": "cnv_abc", "is_private": False}),
    "incidentio": (
        ("01ABC",),
        {"incident": {"id": "01ABC", "has_debrief": True}},
    ),
    "instatus": (("page1", "comp1"), {"id": "comp1", "status": "OPERATIONAL"}),
    "ohdear": (("10",), {"id": 10, "summarized_check_result": "succeeded"}),
    "pagerduty": (("P123",), {"service": {"id": "P123", "status": "active"}}),
    "rootly": (
        ("inc1",),
        {
            "data": {
                "id": "inc1",
                "type": "incidents",
                "attributes": {"private": False},
            },
        },
    ),
    "servicenow": ((_SYS,), {"result": {"sys_id": _SYS, "active": "false"}}),
    "statuscake": (("12",), {"data": {"id": "12", "paused": False}}),
    "youtrack": (("0-6",), {"id": "0-6", "archived": False}),
    "zammad": (("14",), {"id": 14, "article_count": 2}),
}

# Host, route, auth, expected projection, response field and invalid value.
_EXPECTED: Dict[str, Tuple[str, str, str, Data, str, object]] = {
    "betterstack": (
        "incidents.betterstack.com",
        "/api/v8/status-pages/15",
        "bearer",
        {"published": True},
        "data.attributes.published",
        1,
    ),
    "chatwoot": (
        "app.chatwoot.com",
        "/api/v1/accounts/3/conversations/7",
        "bearer",
        {"status": "pending"},
        "status",
        "sent",
    ),
    "freescout": (
        "",
        "/api/conversations/8",
        "header:X-FreeScout-API-Key",
        {"status": "active"},
        "status",
        "unknown",
    ),
    "freshservice": (
        "",
        "/api/v2/tickets/9",
        "basic",
        {"priority": 3},
        "ticket.priority",
        5,
    ),
    "front": (
        "api2.frontapp.com",
        "/conversations/cnv_abc",
        "bearer",
        {"is_private": False},
        "is_private",
        0,
    ),
    "incidentio": (
        "api.incident.io",
        "/v2/incidents/01ABC",
        "bearer",
        {"has_debrief": True},
        "incident.has_debrief",
        "true",
    ),
    "instatus": (
        "api.instatus.com",
        "/v2/page1/components/comp1",
        "bearer",
        {"status": "OPERATIONAL"},
        "status",
        "unknown",
    ),
    "ohdear": (
        "ohdear.app",
        "/api/monitors/10",
        "bearer",
        {"status": "succeeded"},
        "summarized_check_result",
        "unknown",
    ),
    "pagerduty": (
        "api.pagerduty.com",
        "/services/P123",
        "bearer",
        {"status": "active"},
        "service.status",
        "unknown",
    ),
    "rootly": (
        "api.rootly.com",
        "/v1/incidents/inc1",
        "bearer",
        {"private": False},
        "data.attributes.private",
        0,
    ),
    "servicenow": (
        "",
        f"/api/now/table/incident/{_SYS}?sysparm_fields=sys_id,active",
        "basic",
        {"active": False},
        "result.active",
        "1",
    ),
    "statuscake": (
        "api.statuscake.com",
        "/v1/uptime/12",
        "bearer",
        {"paused": False},
        "data.paused",
        "false",
    ),
    "youtrack": (
        "",
        "/api/admin/projects/0-6?fields=id,archived",
        "bearer",
        {"archived": False},
        "archived",
        0,
    ),
    "zammad": (
        "",
        "/api/v1/tickets/14",
        "bearer",
        {"article_count": 2},
        "article_count",
        -1,
    ),
}


def test_inventory() -> None:
    assert PROFILES.keys() == CASES.keys() == _EXPECTED.keys()
    assert len(PROFILES) == 14


@pytest.mark.parametrize("name", CASES)
def test_contract(name: str) -> None:
    profile = PROFILES[name]
    parts, data = CASES[name]
    host, path, auth, result, _, _ = _EXPECTED[name]
    assert len(profile.params) == len(parts)
    assert (profile.host, profile.path.format(*parts), profile.auth) == (
        host,
        path,
        auth,
    )
    assert profile.project(dict(data, description="private"), parts) == result
    with pytest.raises(ConnectError):
        profile.project(data, parts[:-1] + ("777",))


@pytest.mark.parametrize("name", CASES)
def test_invalid_metadata(name: str) -> None:
    parts, data = CASES[name]
    path, invalid = _EXPECTED[name][-2:]
    reply = deepcopy(data)
    obj = reply
    *prefix, key = path.split(".")
    for part in prefix:
        obj = obj[part]
    for value in (invalid, None, [], {}):
        obj[key] = value
        with pytest.raises(ConnectError):
            PROFILES[name].project(reply, parts)
    del obj[key]
    with pytest.raises(ConnectError):
        PROFILES[name].project(reply, parts)


def test_chatwoot_account_mismatch() -> None:
    parts, data = CASES["chatwoot"]
    with pytest.raises(ConnectError):
        PROFILES["chatwoot"].project(dict(data, account_id=4), parts)


@pytest.mark.parametrize("value", [True, 2**31])
def test_article_count_bounds(value: object) -> None:
    with pytest.raises(ConnectError):
        PROFILES["zammad"].project({"id": 14, "article_count": value}, ("14",))


def test_vendor_headers() -> None:
    assert PROFILES["pagerduty"].headers == (
        ("Accept", "application/vnd.pagerduty+json;version=2"),
    )
    headers = (("Content-Type", "application/json"),)
    assert PROFILES["instatus"].headers == headers


@pytest.mark.parametrize("name", ["betterstack", "rootly"])
def test_wrong_resource_type(name: str) -> None:
    parts, data = CASES[name]
    reply = deepcopy(data)
    reply["data"]["type"] = "users"
    with pytest.raises(ConnectError):
        PROFILES[name].project(reply, parts)
