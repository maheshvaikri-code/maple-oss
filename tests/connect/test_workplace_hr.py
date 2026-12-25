# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Synthetic job, scheduling, training and timekeeping contracts."""

from copy import deepcopy
from typing import Dict, Tuple

import pytest

from maple.connect.contract import ConnectError
from maple.connect.devops.profile import Data, Parts
from maple.connect.workplace.hr import PROFILES

CASES: Dict[str, Tuple[Parts, Data]] = {
    "workable": (("J123",), {"shortcode": "J123", "confidential": False}),
    "lever": (("post1",), {"data": {"id": "post1", "state": "internal"}}),
    "freshteam": (("21",), {"id": 21, "remote": True}),
    "deputy": (("5",), {"Id": 5, "Active": False}),
    "calcom": (("7",), {"status": "success", "data": {"id": 7, "isDefault": True}}),
    "calendly": (
        ("evt2",),
        {
            "resource": {
                "uri": "https://api.calendly.com/event_types/evt2",
                "active": False,
            }
        },
    ),
    "checkhq": (("psc_example",), {"id": "psc_example", "pay_frequency": "weekly"}),
    "hubstaff": (("31",), {"project": {"id": 31, "billable": False}}),
    "toggl": (("15", "16"), {"workspace_id": 15, "id": 16, "active": True}),
    "kimai": (("14",), {"id": 14, "visible": False}),
    "frappehr": (("Training",), {"data": {"name": "Training", "is_lwp": 0}}),
    "learnupon": (("41",), {"courses": [{"id": 41, "cataloged": True}]}),
}

_EXPECTED: Dict[str, Tuple[str, str, Data, str, object]] = {
    "workable": ("", "/spi/v3/jobs/J123", {"confidential": False}, "confidential", 0),
    "lever": (
        "api.lever.co",
        "/v1/postings/post1",
        {"state": "internal"},
        "data.state",
        "private",
    ),
    "freshteam": ("", "/api/job_postings/21", {"remote": True}, "remote", 1),
    "deputy": ("", "/api/v1/my/location/5", {"active": False}, "Active", 0),
    "calcom": (
        "api.cal.com",
        "/v2/schedules/7",
        {"default": True},
        "data.isDefault",
        1,
    ),
    "calendly": (
        "api.calendly.com",
        "/event_types/evt2",
        {"active": False},
        "resource.active",
        0,
    ),
    "checkhq": (
        "sandbox.checkhq.com",
        "/pay_schedules/psc_example",
        {"frequency": "weekly"},
        "pay_frequency",
        "daily",
    ),
    "hubstaff": (
        "api.hubstaff.com",
        "/v2/projects/31",
        {"billable": False},
        "project.billable",
        0,
    ),
    "toggl": (
        "api.track.toggl.com",
        "/api/v9/workspaces/15/projects/16",
        {"active": True},
        "active",
        "true",
    ),
    "kimai": ("", "/api/projects/14", {"visible": False}, "visible", "false"),
    "frappehr": (
        "",
        "/api/resource/Leave%20Type/Training",
        {"unpaid": False},
        "data.is_lwp",
        True,
    ),
    "learnupon": (
        "",
        "/api/v1/courses?course_id=41",
        {"cataloged": True},
        "courses.0.cataloged",
        1,
    ),
}


@pytest.mark.parametrize("slug", CASES)
def test_hr_projection(slug: str) -> None:
    assert len(CASES) == 12 and CASES.keys() == PROFILES.keys() == _EXPECTED.keys()
    profile = PROFILES[slug]
    parts, data = CASES[slug]
    host, path, result, key, bad = _EXPECTED[slug]
    assert (profile.host, profile.path.format(*parts)) == (host, path)
    assert profile.auth == ("basic" if slug in ("toggl", "learnupon") else "bearer")
    assert profile.headers == (
        (("cal-api-version", "2024-06-11"),) if slug == "calcom" else ()
    )
    assert profile.project(dict(data, description="private"), parts) == result
    for index in range(len(parts)):
        wrong = parts[:index] + ("99",) + parts[index + 1 :]
        with pytest.raises(ConnectError):
            profile.project(data, wrong)
    malformed = deepcopy(data)
    target = malformed
    *parents, leaf = key.split(".")
    for parent in parents:
        target = target[int(parent)] if isinstance(target, list) else target[parent]
    for invalid in (bad, None):
        target[leaf] = invalid
        with pytest.raises(ConnectError):
            profile.project(malformed, parts)
    del target[leaf]
    with pytest.raises(ConnectError):
        profile.project(malformed, parts)


def test_hr_rejects_ambiguous_or_failed_envelopes() -> None:
    parts, data = CASES["learnupon"]
    for courses in ([], data["courses"] * 2, [None]):
        with pytest.raises(ConnectError):
            PROFILES["learnupon"].project({"courses": courses}, parts)
    parts, data = CASES["calcom"]
    with pytest.raises(ConnectError):
        PROFILES["calcom"].project(dict(data, status="error"), parts)
    with pytest.raises(ConnectError):
        PROFILES["frappehr"].project(
            {"data": {"name": "Training", "is_lwp": 2}}, ("Training",)
        )
    with pytest.raises(ConnectError):
        PROFILES["kimai"].project({"id": True, "visible": True}, ("1",))


def test_deputy_requires_a_positive_int32_location() -> None:
    project = PROFILES["deputy"].project
    maximum = 2**31 - 1
    assert project({"Id": maximum, "Active": True}, (str(maximum),)) == {"active": True}
    for invalid in (0, maximum + 1):
        with pytest.raises(ConnectError):
            project({"Id": invalid, "Active": True}, (str(invalid),))
