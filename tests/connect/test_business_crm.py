# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Synthetic CRM contracts, independent of operator or account data."""

from copy import deepcopy
from typing import Dict, Tuple

import pytest

from maple.connect.business.crm import PROFILES
from maple.connect.contract import ConnectError
from maple.connect.devops.profile import Data, Parts

_LIST = "abcd0123" * 4
_OPP = "01234567-89ab-4cde-8123-456789abcdef"
_SF = "006000000000001AAA"

CASES: Dict[str, Tuple[Parts, Data]] = {
    "brevo": (("12",), {"id": 12, "type": "classic"}),
    "campaignmonitor": ((_LIST,), {"ListID": _LIST, "ConfirmedOptIn": False}),
    "customerio": (("5",), {"campaign": {"id": 5, "active": True}}),
    "dynamics365": ((_OPP,), {"opportunityid": _OPP, "statecode": 2}),
    "freshdesk": (("10",), {"id": 10, "priority": 4}),
    "gorgias": (("11",), {"id": 11, "spam": False}),
    "helpscout": (("13",), {"id": 13, "threads": 3}),
    "hubspot": (("14",), {"id": "14", "archived": False}),
    "intercom": (("15",), {"id": "15", "open": True}),
    "kit": (("16",), {"broadcast": {"id": 16, "public": False}}),
    "mailchimp": (("a12bc",), {"id": "a12bc", "status": "sending"}),
    "mailerlite": (("17",), {"data": {"id": "17", "status": "draft"}}),
    "pipedrive": (("18",), {"success": True, "data": {"id": 18, "order_nr": 2}}),
    "salesforce": ((_SF,), {"Id": _SF, "IsClosed": True}),
    "surveymonkey": (("19",), {"id": "19", "question_count": 0}),
    "typeform": (("formXYZ",), {"id": "formXYZ", "settings": {"is_public": True}}),
    "zendesk": (("20",), {"group": {"id": 20, "default": False}}),
}

# Host, route, authentication, projected result, response field, invalid value.
_EXPECTED: Dict[str, Tuple[str, str, str, Data, str, object]] = {
    "brevo": (
        "api.brevo.com",
        "/v3/emailCampaigns/12",
        "header:api-key",
        {"type": "classic"},
        "type",
        "unknown",
    ),
    "campaignmonitor": (
        "api.createsend.com",
        f"/api/v3.3/lists/{_LIST}.json",
        "basic",
        {"confirmed_opt_in": False},
        "ConfirmedOptIn",
        0,
    ),
    "customerio": (
        "api.customer.io",
        "/v1/campaigns/5",
        "bearer",
        {"active": True},
        "campaign.active",
        1,
    ),
    "dynamics365": (
        "",
        f"/api/data/v9.2/opportunities({_OPP})?$select=opportunityid,statecode",
        "bearer",
        {"statecode": 2},
        "statecode",
        3,
    ),
    "freshdesk": ("", "/api/v2/tickets/10", "basic", {"priority": 4}, "priority", 5),
    "gorgias": ("", "/api/tickets/11", "basic", {"spam": False}, "spam", 0),
    "helpscout": (
        "api.helpscout.net",
        "/v2/conversations/13",
        "bearer",
        {"threads": 3},
        "threads",
        -1,
    ),
    "hubspot": (
        "api.hubapi.com",
        "/crm/v3/owners/14",
        "bearer",
        {"archived": False},
        "archived",
        0,
    ),
    "intercom": (
        "api.intercom.io",
        "/conversations/15",
        "bearer",
        {"open": True},
        "open",
        1,
    ),
    "kit": (
        "api.kit.com",
        "/v5/broadcasts/16",
        "header:X-Kit-Api-Key",
        {"public": False},
        "broadcast.public",
        0,
    ),
    "mailchimp": (
        "api.mailchimp.com",
        "/3.0/campaigns/a12bc?fields=id,status",
        "bearer",
        {"status": "sending"},
        "status",
        "private",
    ),
    "mailerlite": (
        "connect.mailerlite.com",
        "/api/campaigns/17",
        "bearer",
        {"status": "draft"},
        "data.status",
        "unknown",
    ),
    "pipedrive": (
        "",
        "/api/v2/stages/18",
        "header:x-api-token",
        {"order_nr": 2},
        "data.order_nr",
        True,
    ),
    "salesforce": (
        "",
        f"/services/data/v64.0/sobjects/Opportunity/{_SF}?fields=Id,IsClosed",
        "bearer",
        {"closed": True},
        "IsClosed",
        1,
    ),
    "surveymonkey": (
        "api.surveymonkey.com",
        "/v3/surveys/19",
        "bearer",
        {"questions": 0},
        "question_count",
        2**31,
    ),
    "typeform": (
        "api.typeform.com",
        "/forms/formXYZ",
        "bearer",
        {"public": True},
        "settings.is_public",
        1,
    ),
    "zendesk": (
        "",
        "/api/v2/groups/20",
        "bearer",
        {"default": False},
        "group.default",
        0,
    ),
}


@pytest.mark.parametrize("slug", CASES)
def test_reject_wrong_resource_and_invalid_field(slug: str) -> None:
    parts, payload = CASES[slug]
    project = PROFILES[slug].project
    with pytest.raises(ConnectError):
        project(payload, ("other",))
    _, _, _, _, path, invalid = _EXPECTED[slug]
    malformed = deepcopy(payload)
    parent = malformed
    *keys, name = path.split(".")
    for key in keys:
        parent = parent[key]
    parent[name] = invalid
    with pytest.raises(ConnectError):
        project(malformed, parts)
    del parent[name]
    with pytest.raises(ConnectError):
        project(malformed, parts)


@pytest.mark.parametrize("slug", CASES)
def test_crm_contract(slug: str) -> None:
    assert PROFILES.keys() == CASES.keys() == _EXPECTED.keys()
    parts, payload = CASES[slug]
    host, path, auth, expected, _, _ = _EXPECTED[slug]
    profile = PROFILES[slug]
    assert (profile.host, profile.path.format(*parts), profile.auth) == (
        host,
        path,
        auth,
    )
    assert profile.headers == (
        (("Intercom-Version", "2.19"),) if slug == "intercom" else ()
    )
    result = profile.project(dict(payload, notes="private"), parts)
    assert result == expected
    assert all(type(result[key]) is type(value) for key, value in expected.items())


def test_pipedrive_failed_envelope() -> None:
    parts, payload = CASES["pipedrive"]
    with pytest.raises(ConnectError):
        PROFILES["pipedrive"].project(dict(payload, success=False), parts)
