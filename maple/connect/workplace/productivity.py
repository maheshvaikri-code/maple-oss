# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Read a single productivity setting, state or count.

Use delegated access for /me and the primary calendar. Bind the task list
when approving a task (only its own ID is echoed). Require canonical IDs
that fit the reader's component grammar, without escaping or shortening.

https://developers.google.com/workspace/sheets/api/reference/rest/v4/spreadsheets/get
https://developers.google.com/workspace/docs/api/reference/rest/v1/documents/get
https://developers.google.com/workspace/slides/api/reference/rest/v1/presentations/get
https://developers.google.com/workspace/tasks/reference/rest/v1/tasks/get
https://developers.google.com/workspace/calendar/api/v3/reference/events/get
https://developers.google.com/workspace/forms/api/reference/rest/v1/forms/get
https://learn.microsoft.com/en-us/graph/api/todotasklist-get?view=graph-rest-1.0
https://learn.microsoft.com/en-us/graph/api/plannertask-get?view=graph-rest-1.0
https://learn.microsoft.com/en-us/graph/api/notebook-get?view=graph-rest-1.0
https://learn.microsoft.com/en-us/graph/api/resources/plannertask?view=graph-rest-1.0
https://developers.asana.com/reference/getproject
https://raw.githubusercontent.com/Asana/openapi/master/defs/asana_oas.yaml
https://developers.smartsheet.com/api/smartsheet/openapi/sheets/getsheet
https://developers.smartsheet.com/api/smartsheet/guides/basics/authentication
https://docs.taiga.io/api.html
"""

from typing import Dict

from ..devops.profile import Data, Parts, Profile, field, require


def _numeric_id(data: Data, expected: str) -> None:
    value = field(data, "id", int)
    require(0 < value < 2**63 and str(value) == expected)


def _enum(data: Data, path: str, allowed: Parts) -> str:
    value = field(data, path, str)
    require(value in allowed)
    return value


def _sheets(data: Data, parts: Parts) -> Data:
    require(field(data, "spreadsheetId", str) == parts[0])
    return {
        "recalculation": _enum(
            data, "properties.autoRecalc", ("ON_CHANGE", "MINUTE", "HOUR")
        )
    }


def _docs(data: Data, parts: Parts) -> Data:
    require(field(data, "documentId", str) == parts[0])
    modes = (
        "SUGGESTIONS_INLINE",
        "PREVIEW_SUGGESTIONS_ACCEPTED",
        "PREVIEW_WITHOUT_SUGGESTIONS",
    )
    return {"suggestions_view": _enum(data, "suggestionsViewMode", modes)}


def _slides(data: Data, parts: Parts) -> Data:
    require(field(data, "presentationId", str) == parts[0])
    slides = field(data, "slides", list)
    require(1 <= len(slides) <= 10000)
    require(len({field(slide, "objectId", str) for slide in slides}) == len(slides))
    return {"slide_count": len(slides)}


def _forms(data: Data, parts: Parts) -> Data:
    require(field(data, "formId", str) == parts[0])
    return {"quiz": field(data, "settings.quizSettings.isQuiz", bool)}


def _calendar(data: Data, parts: Parts) -> Data:
    require(field(data, "id", str) == parts[0])
    return {"status": _enum(data, "status", ("confirmed", "tentative", "cancelled"))}


def _tasks(data: Data, parts: Parts) -> Data:
    require(field(data, "id", str) == parts[1])
    return {"status": _enum(data, "status", ("needsAction", "completed"))}


def _todo(data: Data, parts: Parts) -> Data:
    require(field(data, "id", str) == parts[0])
    return {"shared": field(data, "isShared", bool)}


def _planner(data: Data, parts: Parts) -> Data:
    require(field(data, "id", str) == parts[0])
    percent = field(data, "percentComplete", int)
    require(0 <= percent <= 100)
    return {"percent_complete": percent}


def _onenote(data: Data, parts: Parts) -> Data:
    require(field(data, "id", str) == parts[0])
    return {"default": field(data, "isDefault", bool)}


def _asana(data: Data, parts: Parts) -> Data:
    require(field(data, "data.gid", str) == parts[0])
    return {"archived": field(data, "data.archived", bool)}


def _smartsheet(data: Data, parts: Parts) -> Data:
    _numeric_id(data, parts[0])
    count = field(data, "totalRowCount", int)
    require(0 <= count <= 1000000)
    return {"row_count": count}


def _taiga(data: Data, parts: Parts) -> Data:
    _numeric_id(data, parts[0])
    return {"private": field(data, "is_private", bool)}


PROFILES: Dict[str, Profile] = {
    "googlesheets": Profile(
        "Google Sheets spreadsheet",
        "sheets.googleapis.com",
        ("spreadsheet_id",),
        "/v4/spreadsheets/{}?fields=spreadsheetId,properties/autoRecalc",
        "bearer",
        _sheets,
    ),
    "googledocs": Profile(
        "Google Docs document",
        "docs.googleapis.com",
        ("document_id",),
        "/v1/documents/{}?fields=documentId,suggestionsViewMode",
        "bearer",
        _docs,
    ),
    "googleslides": Profile(
        "Google Slides presentation",
        "slides.googleapis.com",
        ("presentation_id",),
        "/v1/presentations/{}?fields=presentationId,slides/objectId",
        "bearer",
        _slides,
    ),
    "googleforms": Profile(
        "Google Forms form",
        "forms.googleapis.com",
        ("form_id",),
        "/v1/forms/{}?fields=formId,settings/quizSettings/isQuiz",
        "bearer",
        _forms,
    ),
    "googlecalendar": Profile(
        "Google Calendar primary event",
        "www.googleapis.com",
        ("event_id",),
        "/calendar/v3/calendars/primary/events/{}?fields=id,status",
        "bearer",
        _calendar,
    ),
    "googletasks": Profile(
        "Google Tasks task",
        "tasks.googleapis.com",
        ("list_id", "task_id"),
        "/tasks/v1/lists/{}/tasks/{}?fields=id,status",
        "bearer",
        _tasks,
    ),
    "microsofttodo": Profile(
        "Microsoft To Do list",
        "graph.microsoft.com",
        ("list_id",),
        "/v1.0/me/todo/lists/{}",
        "bearer",
        _todo,
    ),
    "planner": Profile(
        "Microsoft Planner task",
        "graph.microsoft.com",
        ("task_id",),
        "/v1.0/planner/tasks/{}",
        "bearer",
        _planner,
    ),
    "onenote": Profile(
        "Microsoft OneNote notebook",
        "graph.microsoft.com",
        ("notebook_id",),
        "/v1.0/me/onenote/notebooks/{}",
        "bearer",
        _onenote,
    ),
    "asana": Profile(
        "Asana project",
        "app.asana.com",
        ("project_gid",),
        "/api/1.0/projects/{}?opt_fields=gid,archived",
        "bearer",
        _asana,
    ),
    "smartsheet": Profile(
        "Smartsheet sheet",
        "api.smartsheet.com",
        ("sheet_id",),
        "/2.0/sheets/{}?pageSize=1",
        "bearer",
        _smartsheet,
    ),
    "taiga": Profile(
        "Taiga project", "", ("project_id",), "/api/v1/projects/{}", "bearer", _taiga
    ),
}
