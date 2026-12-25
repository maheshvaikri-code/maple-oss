# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Synthetic productivity metadata contracts."""

from copy import deepcopy
from typing import Dict, Tuple

import pytest

from maple.connect.contract import ConnectError
from maple.connect.devops.profile import Data, Parts
from maple.connect.workplace.productivity import PROFILES

CASES: Dict[str, Tuple[Parts, Data]] = {
    "googlesheets": (
        ("sheet1",),
        {"spreadsheetId": "sheet1", "properties": {"autoRecalc": "HOUR"}},
    ),
    "googledocs": (
        ("doc1",),
        {"documentId": "doc1", "suggestionsViewMode": "SUGGESTIONS_INLINE"},
    ),
    "googleslides": (
        ("deck1",),
        {
            "presentationId": "deck1",
            "slides": [{"objectId": "slide01"}, {"objectId": "slide02"}],
        },
    ),
    "googleforms": (
        ("form1",),
        {"formId": "form1", "settings": {"quizSettings": {"isQuiz": True}}},
    ),
    "googlecalendar": (("event21",), {"id": "event21", "status": "tentative"}),
    "googletasks": (("list1", "task1"), {"id": "task1", "status": "needsAction"}),
    "microsofttodo": (("list2",), {"id": "list2", "isShared": False}),
    "planner": (("task2",), {"id": "task2", "percentComplete": 50}),
    "onenote": (("book1",), {"id": "book1", "isDefault": True}),
    "asana": (("12",), {"data": {"gid": "12", "archived": False}}),
    "smartsheet": (("13",), {"id": 13, "totalRowCount": 45}),
    "taiga": (("14",), {"id": 14, "is_private": True}),
}

_EXPECTED: Dict[str, Tuple[str, str, str, Data, str, object]] = {
    "googlesheets": (
        "sheets.googleapis.com",
        "/v4/spreadsheets/sheet1?fields=spreadsheetId,properties/autoRecalc",
        "bearer",
        {"recalculation": "HOUR"},
        "properties.autoRecalc",
        "always",
    ),
    "googledocs": (
        "docs.googleapis.com",
        "/v1/documents/doc1?fields=documentId,suggestionsViewMode",
        "bearer",
        {"suggestions_view": "SUGGESTIONS_INLINE"},
        "suggestionsViewMode",
        "unknown",
    ),
    "googleslides": (
        "slides.googleapis.com",
        "/v1/presentations/deck1?fields=presentationId,slides/objectId",
        "bearer",
        {"slide_count": 2},
        "slides",
        [{"objectId": "a"}, {"objectId": "a"}],
    ),
    "googleforms": (
        "forms.googleapis.com",
        "/v1/forms/form1?fields=formId,settings/quizSettings/isQuiz",
        "bearer",
        {"quiz": True},
        "settings.quizSettings.isQuiz",
        1,
    ),
    "googlecalendar": (
        "www.googleapis.com",
        "/calendar/v3/calendars/primary/events/event21?fields=id,status",
        "bearer",
        {"status": "tentative"},
        "status",
        "private",
    ),
    "googletasks": (
        "tasks.googleapis.com",
        "/tasks/v1/lists/list1/tasks/task1?fields=id,status",
        "bearer",
        {"status": "needsAction"},
        "status",
        "private",
    ),
    "microsofttodo": (
        "graph.microsoft.com",
        "/v1.0/me/todo/lists/list2",
        "bearer",
        {"shared": False},
        "isShared",
        0,
    ),
    "planner": (
        "graph.microsoft.com",
        "/v1.0/planner/tasks/task2",
        "bearer",
        {"percent_complete": 50},
        "percentComplete",
        101,
    ),
    "onenote": (
        "graph.microsoft.com",
        "/v1.0/me/onenote/notebooks/book1",
        "bearer",
        {"default": True},
        "isDefault",
        "false",
    ),
    "asana": (
        "app.asana.com",
        "/api/1.0/projects/12?opt_fields=gid,archived",
        "bearer",
        {"archived": False},
        "data.archived",
        1,
    ),
    "smartsheet": (
        "api.smartsheet.com",
        "/2.0/sheets/13?pageSize=1",
        "bearer",
        {"row_count": 45},
        "totalRowCount",
        -1,
    ),
    "taiga": ("", "/api/v1/projects/14", "bearer", {"private": True}, "is_private", 0),
}


def test_inventory() -> None:
    assert PROFILES.keys() == CASES.keys() == _EXPECTED.keys()
    assert len(PROFILES) == 12


@pytest.mark.parametrize("name", CASES)
def test_contract(name: str) -> None:
    profile = PROFILES[name]
    parts, response = CASES[name]
    host, path, auth, expected, _, _ = _EXPECTED[name]
    assert len(profile.params) == len(parts)
    assert (profile.host, profile.path.format(*parts), profile.auth) == (
        host,
        path,
        auth,
    )
    assert profile.project(dict(response, description="private"), parts) == expected
    with pytest.raises(ConnectError):
        profile.project(response, parts[:-1] + ("wrong",))


@pytest.mark.parametrize("name", CASES)
def test_invalid_metadata(name: str) -> None:
    parts, response = CASES[name]
    path, invalid = _EXPECTED[name][-2:]
    reply = deepcopy(response)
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


@pytest.mark.parametrize("percent", [True, -1, 100.0])
def test_invalid_progress(percent: object) -> None:
    parts, data = CASES["planner"]
    with pytest.raises(ConnectError):
        PROFILES["planner"].project(dict(data, percentComplete=percent), parts)


@pytest.mark.parametrize("slides", [[None], [{}], [{}] * 10001])
def test_invalid_slides(slides: object) -> None:
    parts, data = CASES["googleslides"]
    with pytest.raises(ConnectError):
        PROFILES["googleslides"].project(dict(data, slides=slides), parts)
