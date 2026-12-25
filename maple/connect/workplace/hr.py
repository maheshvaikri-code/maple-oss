# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Read one job, schedule, project, leave type or course property.

Use OAuth for Lever and Frappe HR. Toggl Basic takes API token:api_token,
LearnUpon takes API key:API secret. Check targets the sandbox only.

https://workable.readme.io/reference/jobsshortcode
https://hire.lever.co/developer/documentation
https://developers.freshteam.com/api/
https://developer.deputy.com/reference/getlocationbyid
https://developer.deputy.com/docs/company
https://cal.com/docs/api-reference/v2/schedules/get-a-schedule
https://developer.calendly.com/api-docs/calendly-api/event-types/get-event-type
https://docs.checkhq.com/reference/get-a-pay-schedule
https://docs.checkhq.com/reference/create-a-pay-schedule
https://developer.hubstaff.com/reference/projects/
https://engineering.toggl.com/docs/track/projects/
https://www.kimai.org/documentation/rest-api.html
https://github.com/kimai/kimai/blob/main/src/API/ProjectController.php
https://docs.frappe.io/framework/user/en/api/rest
https://github.com/frappe/hrms/blob/develop/hrms/hr/doctype/leave_type/leave_type.json
https://docs.learnupon.com/api/
"""

from typing import Dict

from ..devops.profile import Data, Parts, Profile, field, require


def _number(data: Data, path: str, expected: str) -> None:
    value = field(data, path, int)
    require(0 < value < 2**63 and str(value) == expected)


def _workable(data: Data, parts: Parts) -> Data:
    require(field(data, "shortcode", str) == parts[0])
    return {"confidential": field(data, "confidential", bool)}


def _lever(data: Data, parts: Parts) -> Data:
    require(field(data, "data.id", str) == parts[0])
    state = field(data, "data.state", str)
    require(
        state in ("published", "internal", "closed", "draft", "pending", "rejected")
    )
    return {"state": state}


def _freshteam(data: Data, parts: Parts) -> Data:
    _number(data, "id", parts[0])
    return {"remote": field(data, "remote", bool)}


def _deputy(data: Data, parts: Parts) -> Data:
    location = field(data, "Id", int)
    require(0 < location < 2**31 and str(location) == parts[0])
    return {"active": field(data, "Active", bool)}


def _calcom(data: Data, parts: Parts) -> Data:
    require(field(data, "status", str) == "success")
    _number(data, "data.id", parts[0])
    return {"default": field(data, "data.isDefault", bool)}


def _calendly(data: Data, parts: Parts) -> Data:
    require(
        field(data, "resource.uri", str)
        == f"https://api.calendly.com/event_types/{parts[0]}"
    )
    return {"active": field(data, "resource.active", bool)}


def _checkhq(data: Data, parts: Parts) -> Data:
    require(field(data, "id", str) == parts[0])
    frequency = field(data, "pay_frequency", str)
    require(
        frequency
        in ("weekly", "biweekly", "semimonthly", "monthly", "quarterly", "annually")
    )
    return {"frequency": frequency}


def _hubstaff(data: Data, parts: Parts) -> Data:
    _number(data, "project.id", parts[0])
    return {"billable": field(data, "project.billable", bool)}


def _toggl(data: Data, parts: Parts) -> Data:
    _number(data, "workspace_id", parts[0])
    _number(data, "id", parts[1])
    return {"active": field(data, "active", bool)}


def _kimai(data: Data, parts: Parts) -> Data:
    _number(data, "id", parts[0])
    return {"visible": field(data, "visible", bool)}


def _frappehr(data: Data, parts: Parts) -> Data:
    require(field(data, "data.name", str) == parts[0])
    flag = field(data, "data.is_lwp", int)
    require(flag in (0, 1))
    return {"unpaid": flag == 1}


def _learnupon(data: Data, parts: Parts) -> Data:
    courses = field(data, "courses", list)
    require(len(courses) == 1)
    _number(courses[0], "id", parts[0])
    return {"cataloged": field(courses[0], "cataloged", bool)}


PROFILES: Dict[str, Profile] = {
    "workable": Profile(
        "Workable job", "", ("shortcode",), "/spi/v3/jobs/{0}", "bearer", _workable
    ),
    "lever": Profile(
        "Lever posting",
        "api.lever.co",
        ("posting",),
        "/v1/postings/{0}",
        "bearer",
        _lever,
    ),
    "freshteam": Profile(
        "Freshteam job posting",
        "",
        ("posting",),
        "/api/job_postings/{0}",
        "bearer",
        _freshteam,
    ),
    "deputy": Profile(
        "Deputy location",
        "",
        ("location",),
        "/api/v1/my/location/{0}",
        "bearer",
        _deputy,
    ),
    "calcom": Profile(
        "Cal.com schedule",
        "api.cal.com",
        ("schedule",),
        "/v2/schedules/{0}",
        "bearer",
        _calcom,
        (("cal-api-version", "2024-06-11"),),
    ),
    "calendly": Profile(
        "Calendly event type",
        "api.calendly.com",
        ("event_type",),
        "/event_types/{0}",
        "bearer",
        _calendly,
    ),
    "checkhq": Profile(
        "Check sandbox pay schedule",
        "sandbox.checkhq.com",
        ("schedule",),
        "/pay_schedules/{0}",
        "bearer",
        _checkhq,
    ),
    "hubstaff": Profile(
        "Hubstaff project",
        "api.hubstaff.com",
        ("project",),
        "/v2/projects/{0}",
        "bearer",
        _hubstaff,
    ),
    "toggl": Profile(
        "Toggl Track project",
        "api.track.toggl.com",
        ("workspace", "project"),
        "/api/v9/workspaces/{0}/projects/{1}",
        "basic",
        _toggl,
    ),
    "kimai": Profile(
        "Kimai project", "", ("project",), "/api/projects/{0}", "bearer", _kimai
    ),
    "frappehr": Profile(
        "Frappe HR leave type",
        "",
        ("leave_type",),
        "/api/resource/Leave%20Type/{0}",
        "bearer",
        _frappehr,
    ),
    "learnupon": Profile(
        "LearnUpon course",
        "",
        ("course",),
        "/api/v1/courses?course_id={0}",
        "basic",
        _learnupon,
    ),
}
